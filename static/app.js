let tickets = [];


const ticketList =
    document.getElementById("ticketList");

const searchInput =
    document.getElementById("searchInput");

const createTicketButton =
    document.getElementById("createTicketButton");

const createTicketModal =
    document.getElementById("createTicketModal");

const createTicketForm =
    document.getElementById("createTicketForm");

const ticketTitleInput =
    document.getElementById("ticketTitleInput");

const ticketPriorityInput =
    document.getElementById("ticketPriorityInput");

const cancelCreateTicketButton =
    document.getElementById("cancelCreateTicketButton");

const submitCreateTicketButton =
    document.getElementById("submitCreateTicketButton");

const createTicketError =
    document.getElementById("createTicketError");


async function sendMessageText(
    text,
    showUserMessage = true
) {

    if (showUserMessage) {

        addMessage(
            "user",
            text
        );
    }


    sendButton.disabled = true;
    sendButton.textContent =
        "处理中...";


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


        await loadTickets();


    } catch (error) {

        addMessage(
            "assistant",
            `请求失败：${error.message}`
        );

    } finally {

        sendButton.disabled = false;
        sendButton.textContent =
            "发送";

        messageInput.focus();
    }
}


async function loadTickets() {

    ticketList.innerHTML =
        `<div class="loading">正在加载工单...</div>`;


    try {

        const response =
            await fetch("/tickets");


        if (!response.ok) {
            throw new Error("获取工单失败");
        }


        tickets =
            await response.json();


        renderTickets(tickets);

    } catch (error) {

        ticketList.innerHTML = `
            <div class="empty">
                无法加载工单：${escapeHtml(error.message)}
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

            <div class="message-body">
                <div class="message-content"></div>
            </div>
        `;

    } else {

        message.innerHTML = `
            <div class="message-body">
                <div class="message-content"></div>
            </div>
        `;

    }


    message
        .querySelector(".message-content")
        .textContent = text;


    /*
     * 如果 Agent 正在等待删除确认，
     * 显示 HITL 按钮。
     */
    if (
        role === "assistant"
        && isDeleteConfirmation(text)
    ) {

        const actions =
            document.createElement("div");

        actions.className =
            "confirm-actions";


        const confirmButton =
            document.createElement("button");

        confirmButton.className =
            "confirm-delete-btn";

        confirmButton.textContent =
            "确认删除";


        const cancelButton =
            document.createElement("button");

        cancelButton.className =
            "cancel-delete-btn";

        cancelButton.textContent =
            "取消";


        confirmButton.addEventListener(
            "click",
            function () {

                disableActionButtons(actions);

                sendMessageText(
                    "确认",
                    false
                );
            }
        );


        cancelButton.addEventListener(
            "click",
            function () {

                disableActionButtons(actions);

                sendMessageText(
                    "取消",
                    false
                );
            }
        );


        actions.appendChild(
            confirmButton
        );

        actions.appendChild(
            cancelButton
        );


        message
            .querySelector(".message-body")
            .appendChild(actions);
    }


    chatMessages.appendChild(
        message
    );


    chatMessages.scrollTop =
        chatMessages.scrollHeight;
}

function isDeleteConfirmation(text) {

    return (
        text.includes("确认删除")
        && text.includes("确认")
        && text.includes("取消")
    );
}


function disableActionButtons(container) {

    const buttons =
        container.querySelectorAll(
            "button"
        );

    buttons.forEach(button => {
        button.disabled = true;
    });
}


/* MVP 创建工单表单 */

function openCreateTicketModal() {
    createTicketError.textContent = "";
    createTicketModal.hidden = false;
    ticketTitleInput.focus();
}


function closeCreateTicketModal() {
    createTicketModal.hidden = true;
    createTicketForm.reset();
    createTicketError.textContent = "";
}


async function createTicket(event) {
    event.preventDefault();

    const title = ticketTitleInput.value.trim();

    if (!title) {
        createTicketError.textContent = "请输入工单标题";
        return;
    }

    submitCreateTicketButton.disabled = true;
    submitCreateTicketButton.textContent = "创建中...";
    createTicketError.textContent = "";

    try {
        const response = await fetch("/tickets", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                title,
                priority: ticketPriorityInput.value
            })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(
                errorData.detail || "创建工单失败"
            );
        }

        closeCreateTicketModal();
        await loadTickets();

    } catch (error) {
        createTicketError.textContent = error.message;

    } finally {
        submitCreateTicketButton.disabled = false;
        submitCreateTicketButton.textContent = "创建";
    }
}


createTicketButton.addEventListener(
    "click",
    openCreateTicketModal
);


cancelCreateTicketButton.addEventListener(
    "click",
    closeCreateTicketModal
);


createTicketForm.addEventListener(
    "submit",
    createTicket
);


function sendMessage() {

    const text =
        messageInput.value.trim();


    if (!text || sendButton.disabled) {
        return;
    }


    messageInput.value = "";

    sendMessageText(text);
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


/* 页面打开时自动加载 */
loadTickets();
