let tickets = [];


const ticketList =
    document.getElementById("ticketList");

const searchInput =
    document.getElementById("searchInput");


async function loadTickets() {

    ticketList.innerHTML =
        `<div class="loading">正在加载工单...</div>`;

    try {

        const response =
            await fetch("/tickets");


        if (!response.ok) {
            throw new Error(
                "获取工单失败"
            );
        }


        tickets =
            await response.json();


        renderTickets(tickets);

    } catch (error) {

        ticketList.innerHTML = `
            <div class="empty">
                无法加载工单：
                ${error.message}
            </div>
        `;

    }

}


function renderTickets(data) {

    if (data.length === 0) {

        ticketList.innerHTML = `
            <div class="empty">
                暂无工单
            </div>
        `;

        return;
    }


    ticketList.innerHTML =
        data.map(ticket => `

            <div class="ticket-card">

                <div class="ticket-top">

                    <div class="ticket-title">
                        ${escapeHtml(ticket.title)}
                    </div>

                    <div class="ticket-id">
                        #${ticket.id}
                    </div>

                </div>


                <div class="ticket-tags">

                    <span
                        class="tag
                        priority-${ticket.priority}"
                    >
                        ${ticket.priority}
                    </span>


                    <span
                        class="tag
                        status-${ticket.status}"
                    >
                        ${ticket.status}
                    </span>

                </div>

            </div>

        `).join("");

}


/* 搜索 */

searchInput.addEventListener(
    "input",
    function () {

        const keyword =
            this.value
                .trim()
                .toLowerCase();


        const result =
            tickets.filter(ticket =>

                ticket.title
                    .toLowerCase()
                    .includes(keyword)

            );


        renderTickets(result);

    }
);


/* 防止数据库内容直接被当 HTML 执行 */

function escapeHtml(text) {

    const div =
        document.createElement("div");

    div.textContent = text;

    return div.innerHTML;

}


/* 页面打开时自动加载 */

loadTickets();

const messageInput =
    document.getElementById("messageInput");

const sendButton =
    document.getElementById("sendButton");

const chatMessages =
    document.getElementById("chatMessages");


function getSessionId() {

    let sessionId =
        localStorage.getItem("ticket_agent_session_id");

    if (!sessionId) {

        sessionId = crypto.randomUUID();

        localStorage.setItem(
            "ticket_agent_session_id",
            sessionId
        );
    }

    return sessionId;
}

function addMessage(role, text) {

    const message =
        document.createElement("div");

    message.className =
        `message ${
            role === "user"
                ? "user-message"
                : "assistant-message"
        }`;


    if (role === "assistant") {

        message.innerHTML = `
            <div class="message-avatar">
                AI
            </div>

            <div class="message-content"></div>
        `;

    } else {

        message.innerHTML = `
            <div class="message-content"></div>
        `;

    }


    message
        .querySelector(".message-content")
        .textContent = text;


    chatMessages.appendChild(message);


    chatMessages.scrollTop =
        chatMessages.scrollHeight;
}

async function sendMessage() {

    const text =
        messageInput.value.trim();


    if (!text) {
        return;
    }


    addMessage(
        "user",
        text
    );


    messageInput.value = "";


    sendButton.disabled = true;
    sendButton.textContent = "处理中...";


    try {

        const response =
            await fetch("/chat", {

                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({

                    session_id:
                        getSessionId(),

                    message:
                        text
                })

            });


        if (!response.ok) {

            let errorMessage =
                "Agent 请求失败";


            try {

                const errorData =
                    await response.json();

                errorMessage =
                    errorData.detail
                    || errorMessage;

            } catch (_) {
            }


            throw new Error(
                errorMessage
            );
        }


        const data =
            await response.json();


        addMessage(
            "assistant",
            data.reply
        );


        /*
         * Agent 可能创建、修改或删除工单，
         * 所以每次聊天完成后重新加载左侧列表。
         */
        await loadTickets();


    } catch (error) {

        addMessage(
            "assistant",
            `请求失败：${error.message}`
        );

    } finally {

        sendButton.disabled = false;
        sendButton.textContent = "发送";

        messageInput.focus();
    }
}

sendButton.addEventListener(
    "click",
    sendMessage
);

messageInput.addEventListener(
    "keydown",
    function (event) {

        if (
            event.key === "Enter"
            && !event.shiftKey
        ) {

            event.preventDefault();

            sendMessage();
        }

    }
);