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
    state.className = data?.status === "success" ? "success" : "failure";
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
        const statusText = step.status === "rejected" ? "已拒絕" : success ? "成功" : "失敗";
        outcome.textContent = statusText + " · " + step.elapsed_ms + " ms";
        row.append(label, outcome);
        item.append(row);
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
    finish("成功", data);
    source.hidden = !data.steps.some(step =>
      step.type === "tool" && step.name === "search_knowledge" && step.status === "success"
    );
    answer.textContent = data.answer;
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
