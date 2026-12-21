const select = selector => document.querySelector(selector);
const form = select("form");
const question = select("#question");
const answer = select("#answer");
const error = select("#error");
const source = select("#source");
const send = select("#send");
const historyList = select("ol");

for (const button of document.querySelectorAll(".examples button")) {
  button.onclick = () => {
    question.value = button.textContent;
    question.focus();
  };
}
question.onkeydown = event => {
  if (event.ctrlKey && event.key === "Enter" && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
};

function beginRecord() {
  const item = document.createElement("li");
  const time = document.createElement("time");
  time.textContent = new Date().toLocaleTimeString("zh-TW", {hour12: false});
  const state = document.createElement("strong");
  state.textContent = "處理中";
  const details = document.createElement("div");
  item.append(time, state, details);
  historyList.prepend(item);
  if (historyList.children.length > 20) historyList.lastChild.remove();
  select("#blank").hidden = true;
  select("#count").textContent = historyList.children.length;
  return (status, data) => {
    state.textContent = status;
    state.className = data?.status === "pending" ? "pending"
      : data?.status === "success" ? "success" : "failure";
    if (data?.model && Number.isFinite(data.elapsed_ms)) {
      details.textContent = data.model + " · " + data.elapsed_ms + " ms";
      data.steps.forEach((step, index) => {
        const row = document.createElement("div");
        row.className = "step";
        const label = document.createElement("span");
        const kind = step.protocol === "MCP" ? "MCP 工具 (" + step.transport + ")"
          : step.type === "model" ? "模型" : "工具";
        label.textContent = (index + 1) + ". " + kind + " · " + step.name;
        const outcome = document.createElement("span");
        const success = step.status === "success";
        outcome.className = success ? "success" : "failure";
        if (step.status === "pending") outcome.className = "pending";
        const statusText = step.status === "pending" ? "等待確認"
          : step.status === "rejected" ? "已拒絕" : success ? "成功" : "失敗";
        outcome.textContent = statusText + " · " + step.elapsed_ms + " ms";
        row.append(label, outcome);
        item.append(row);
        if (step.retrieval === "RAG") {
          const detail = element("div", "RAG 向量檢索 · " + step.result_count
            + " 個段落 · " + step.retrieval_ms + " ms");
          detail.className = "step";
          item.append(detail);
        }
      });
    }
  };
}

form.onsubmit = async event => {
  event.preventDefault();
  if (send.disabled) return;
  const prompt = question.value.trim();
  error.hidden = true;
  source.hidden = true;
  select("#citations").hidden = true;
  select("#references").replaceChildren();
  select("#authority").hidden = true;
  if (!prompt) {
    error.textContent = "請輸入問題，內容不可只有空白。";
    error.hidden = false;
    question.focus();
    return;
  }
  send.disabled = question.readOnly = true;
  for (const button of form.querySelectorAll("button")) button.disabled = true;
  answer.className = "empty loading";
  answer.textContent = "正在等待 Ollama 回答…";
  const finish = beginRecord();
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: prompt})
    });
    const data = await response.json();
    if (!response.ok) {
      finish("失敗 · HTTP " + response.status, data);
      error.textContent = response.status === 422
        ? "請輸入 1 至 4,000 字的問題。"
        : data.error || "伺服器發生錯誤，請稍後再試。";
      error.hidden = false;
      answer.textContent = "";
      return;
    }
    finish(data.pending ? "等待確認 · " + data.pending.id.slice(0, 8) : "成功", data);
    if (data.pending) {
      revision++;
      select("#notice").textContent = "";
      select("#drafts").prepend(ticketCard(data.pending));
      select("#tickets").scrollIntoView({block: "nearest"});
    }
    source.hidden = !data.sources.length;
    select("#citations").hidden = !data.sources.length;
    for (const chunk of data.sources) {
      const card = document.createElement("article");
      const summary = chunk.text.length > 150 ? chunk.text.slice(0, 150) + "…" : chunk.text;
      card.append(element("small", chunk.id + " · " + chunk.file),
        element("h4", chunk.title + " ／ " + chunk.section), element("p", summary));
      select("#references").append(card);
    }
    answer.textContent = data.answer;
    select("#authority").hidden = false;
  } catch {
    finish("未取得有效回應");
    error.textContent = "無法取得 API 回應，請檢查網頁服務後再試。";
    error.hidden = false;
    answer.textContent = "";
  } finally {
    answer.className = "";
    question.readOnly = false;
    for (const button of form.querySelectorAll("button")) button.disabled = false;
  }
};

const notice = select("#notice");

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function ticketCard(ticket) {
  const card = document.createElement("article");
  const pending = Boolean(ticket.id);
  const prefix = pending ? "待確認 · " + ticket.id.slice(0, 8) : ticket.number;
  const date = new Date((ticket.expires_at || ticket.created_at) * 1000);
  const info = pending ? "確認期限" : ticket.status + " · 建立時間";
  card.append(
    element("strong", prefix + " ｜ " + ticket.title),
    element("p", ticket.description),
    element("small", [ticket.category, "優先程度 " + ticket.priority,
      info + " " + date.toLocaleString("zh-TW")].join(" · "))
  );
  if (pending) {
    const actions = document.createElement("div");
    actions.className = "actions";
    for (const [action, label] of [["confirm", "確認建立"], ["cancel", "取消"]]) {
      const button = element("button", label);
      button.type = "button";
      button.className = action;
      button.onclick = () => decideTicket(ticket.id, action, card);
      actions.append(button);
    }
    card.append(actions);
  }
  return card;
}

let revision = 0;
async function refreshTickets() {
  const current = ++revision;
  try {
    const response = await fetch("/api/tickets", {cache: "no-store"});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (current !== revision) return;
    select("#drafts").replaceChildren(...data.pending.map(ticketCard));
    const recent = select("#recent");
    recent.replaceChildren(...data.tickets.map(ticketCard));
    if (!data.tickets.length) recent.append(element("small", "尚無已建立的工單"));
  } catch {
    notice.textContent += " 無法更新清單，請重新整理。";
  }
}

async function decideTicket(id, action, card) {
  for (const button of card.querySelectorAll("button")) button.disabled = true;
  const finish = beginRecord();
  const prefix = id.slice(0, 8) + " · ";
  try {
    const response = await fetch("/api/tickets/" + id + "/decision", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({action})
    });
    const data = await response.json();
    const message = response.ok
      ? data.state === "approved" ? "人工批准 · 已建立 " + data.number : "使用者已取消"
      : data.error || "操作失敗";
    notice.textContent = prefix + message;
    if (response.ok) select("#authority").hidden = true;
    finish(prefix + message, {status: response.ok ? "success" : "error"});
  } catch {
    notice.textContent = "未收到操作結果，請核對工單清單。";
    finish(prefix + notice.textContent);
  } finally {
    for (const button of card.querySelectorAll("button")) button.disabled = false;
    await refreshTickets();
  }
}

refreshTickets();
