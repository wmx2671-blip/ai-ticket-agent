import json
import re

from app.llm_service import client, MODEL
from app import tools


# =========================================================
# 1. 给 LLM 看的 Tool Schema
# =========================================================

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_ticket",
            "description": "根据工单ID查询工单详细信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {
                        "type": "integer",
                        "description": "要查询的工单ID"
                    }
                },
                "required": ["ticket_id"],
                "additionalProperties": False
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "创建一个新的工单",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "工单标题"
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "normal", "high"],
                        "description": "工单优先级"
                    }
                },
                "required": ["title", "priority"],
                "additionalProperties": False
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_tickets",
            "description": "查询系统中的全部工单",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "search_tickets",
            "description": "根据关键词搜索相关工单，例如打印机、网络、电脑相关工单",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "搜索工单使用的关键词"
                    }
                },
                "required": ["keyword"],
                "additionalProperties": False
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "update_ticket",
            "description": (
                "修改指定工单。"
                "只传用户明确要求修改的字段，未提到的字段不要修改。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {
                        "type": "integer",
                        "description": "需要修改的工单ID"
                    },
                    "title": {
                        "type": "string",
                        "description": "新的工单标题"
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "normal", "high"],
                        "description": "新的工单优先级"
                    },
                    "status": {
                        "type": "string",
                        "enum": ["pending", "processing", "completed"],
                        "description": "新的工单状态"
                    }
                },
                "required": ["ticket_id"],
                "additionalProperties": False
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "request_delete_ticket",
            "description": (
                "当用户明确提出删除某个指定ID的工单时调用。"
                "不要自行询问用户是否确认。"
                "真正的删除和确认流程由后端程序负责。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {
                        "type": "integer",
                        "description": "用户请求删除的工单ID"
                    }
                },
                "required": ["ticket_id"],
                "additionalProperties": False
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "检索本地 IT 运维知识库、SOP 和 FAQ。回答故障排查、操作步骤或政策问题前，应先使用此工具获取依据。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "用于检索知识库的完整问题或关键词"
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回的资料片段数，默认 3，最大 5"
                    }
                },
                "required": ["query"],
                "additionalProperties": False
            }
        }
    }
]


# =========================================================
# 2. 普通 Tool 名称 -> Python 函数
# 删除工具故意不放在这里
# =========================================================

TOOL_HANDLERS = {
    "get_ticket": tools.get_ticket_tool,
    "create_ticket": tools.create_ticket_tool,
    "list_tickets": tools.list_tickets_tool,
    "search_tickets": tools.search_tickets_tool,
    "update_ticket": tools.update_ticket_tool,
    "search_knowledge_base": tools.search_knowledge_base_tool
}


# =========================================================
# 3. 当前对话 Memory
# =========================================================

SYSTEM_PROMPT = (
    "你是一个智能工单助手。"
    "查询、创建、修改和搜索工单时应使用真实工具，不要编造工单数据。"
    "当用户明确要求删除某个具体工单时，"
    "直接调用 request_delete_ticket 工具。"
    "不要自行询问用户是否确认删除，"
    "删除确认完全由后端程序负责。"
    "当用户询问 IT 故障排查、操作流程、SOP、FAQ 或政策时，先调用 search_knowledge_base，"
    "并只基于检索结果作答；若没有检索到资料，要明确说明。"
)


sessions = {}


def get_session(session_id: str):

    if session_id not in sessions:

        sessions[session_id] = {
            "conversation_history": [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                }
            ],

            "pending_action": {
                "type": None,
                "ticket_id": None
            }
        }

    return sessions[session_id]


# =========================================================
# 5. 用户确认 / 取消识别
# =========================================================

def normalize_message(message: str):
    return re.sub(
        r"[\s，,。.!！?？、]+",
        "",
        message
    ).lower()


def is_confirm_message(message: str):
    text = normalize_message(message)

    confirm_words = {
        "确认",
        "确定",
        "确认删除",
        "确定删除",
       
    }

    return text in confirm_words


def is_cancel_message(message: str):
    text = normalize_message(message)

    cancel_words = {
        "取消",
        "取消删除",
        "不删",
        "不要删除",
        "不删除",
        "算了"
  
    }

    return text in cancel_words

def parse_tool_arguments(arguments: str):
    try:
        result = json.loads(arguments)

    except json.JSONDecodeError as e:
        raise ValueError(
            "模型返回的 Tool 参数不是合法 JSON"
        ) from e

    if not isinstance(result, dict):
        raise ValueError(
            "模型返回的 Tool 参数格式不正确"
        )

    return result


def serialize_assistant_tool_message(response_message):
    """把 Groq SDK 消息转换成可重复发送的标准消息字典。"""
    return {
        "role": "assistant",
        "content": response_message.content,
        "tool_calls": [
            {
                "id": tool_call.id,
                "type": "function",
                "function": {
                    "name": tool_call.function.name,
                    "arguments": tool_call.function.arguments
                }
            }
            for tool_call in response_message.tool_calls
        ]
    }

MAX_HISTORY_TURNS = 10


def trim_conversation_history(conversation_history):
    """
    保留 system prompt + 最近 MAX_HISTORY_TURNS 轮用户对话
    """

    if not conversation_history:
        return

    # 找出所有 user 消息的位置
    user_indexes = [
        index
        for index, message in enumerate(conversation_history)
        if message.get("role") == "user"
    ]

    # 没超过限制，不需要裁剪
    if len(user_indexes) <= MAX_HISTORY_TURNS:
        return

    # 找到最近 10 轮对话开始的位置
    start_index = user_indexes[-MAX_HISTORY_TURNS]

    # 永远保留 system prompt
    system_messages = [
        message
        for message in conversation_history
        if message.get("role") == "system"
    ]

    recent_messages = conversation_history[start_index:]

    conversation_history[:] = (
        system_messages + recent_messages
    )


# =========================================================
# 6. Agent 主流程
# =========================================================

def run_agent(session_id: str, message: str):
    session = get_session(session_id)

    conversation_history = session["conversation_history"]


     # 限制会话历史长度
    trim_conversation_history(
        conversation_history
    )

    pending_action = session["pending_action"]

    # =====================================================
    # 1. 处理等待确认的删除操作
    # =====================================================

    if pending_action["type"] == "delete_ticket":

        conversation_history.append(
            {
                "role": "user",
                "content": message
            }
        )

        # 用户取消
        if is_cancel_message(message):

            ticket_id = pending_action["ticket_id"]

            session["pending_action"] = {
                   "type": None,
                   "ticket_id": None
}

            final_text = f"已取消删除 {ticket_id} 号工单。"

            conversation_history.append(
                {
                    "role": "assistant",
                    "content": final_text
                }
            )

            return final_text

        # 用户确认
        if is_confirm_message(message):

            ticket_id = pending_action["ticket_id"]

            result = tools.delete_ticket_tool(
                ticket_id=ticket_id
            )

            session["pending_action"] = {
                    "type": None,
                    "ticket_id": None
}

            if result.get("success"):
                final_text = f"已成功删除 {ticket_id} 号工单。"
            else:
                final_text = (
                    f"删除 {ticket_id} 号工单失败："
                    f"{result.get('message', '未知错误')}"
                )

            conversation_history.append(
                {
                    "role": "assistant",
                    "content": final_text
                }
            )

            return final_text

        # 既没有确认，也没有取消
        final_text = (
            f"当前正在等待确认删除 "
            f"{pending_action['ticket_id']} 号工单。"
            f"请回复“确认”或“取消”。"
        )

        conversation_history.append(
            {
                "role": "assistant",
                "content": final_text
            }
        )

        return final_text

    # =====================================================
    # 2. 正常用户消息加入对话历史
    # =====================================================

    conversation_history.append(
        {
            "role": "user",
            "content": message
        }
    )

    # =====================================================
    # 3. Agent Tool Calling 循环
    # =====================================================

    max_tool_rounds = 5

    for _ in range(max_tool_rounds):

        # 每一轮都把工具提供给 LLM
        response = client.chat.completions.create(
            model=MODEL,
            messages=conversation_history,
            tools=TOOL_SCHEMAS,
            tool_choice="auto"
        )

        response_message = response.choices[0].message

        # =================================================
        # 4. 模型不再调用 Tool
        # 说明整个任务已经完成
        # =================================================

        if not response_message.tool_calls:

            final_text = (
                response_message.content
                or "操作已完成。"
            )

            conversation_history.append(
                {
                    "role": "assistant",
                    "content": final_text
                }
            )

            return final_text

        # =================================================
        # 5. 先检查是否存在删除请求
        # =================================================

        for tool_call in response_message.tool_calls:

            function_name = tool_call.function.name

            function_args = parse_tool_arguments(
                tool_call.function.arguments
)

            if function_name == "request_delete_ticket":

                ticket_id = function_args["ticket_id"]

                session["pending_action"] = {
                     "type": "delete_ticket",
                     "ticket_id": ticket_id
}

                confirmation_text = (
                    f"确认删除 {ticket_id} 号工单吗？"
                    f"回复“确认”或“取消”。"
                )

                conversation_history.append(
                    {
                        "role": "assistant",
                        "content": confirmation_text
                    }
                )

                return confirmation_text

        # =================================================
        # 6. 保存模型的 Tool Call
        # =================================================

        conversation_history.append(
            serialize_assistant_tool_message(
                response_message
            )
        )

        # =================================================
        # 7. 执行本轮所有普通 Tool
        # =================================================

        for tool_call in response_message.tool_calls:

            function_name = tool_call.function.name

            function_args = parse_tool_arguments(
                   tool_call.function.arguments
)

            handler = TOOL_HANDLERS.get(function_name)

            if handler is None:

                result = {
                    "success": False,
                    "message": f"Unknown tool: {function_name}"
                }

            else:

                try:
                    result = handler(**function_args)

                except Exception as e:
                    result = {
                        "success": False,
                        "message": str(e)
                    }

            # 把真实 Tool 结果交回 LLM
            conversation_history.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": function_name,
                    "content": json.dumps(
                        result,
                        ensure_ascii=False
                    )
                }
            )

        # 注意：
        # 这里不 return
        #
        # 会重新回到 for 循环顶部，
        # 再问一次 LLM：
        #
        # “还有没有 Tool 需要调用？”
        #
        # 如果有 -> 继续执行
        # 如果没有 -> 返回最终回答

    # =====================================================
    # 8. 防止 Agent 无限调用工具
    # =====================================================

    final_text = "工具调用次数过多，本次任务已停止。"

    conversation_history.append(
        {
            "role": "assistant",
            "content": final_text
        }
    )

    return final_text
