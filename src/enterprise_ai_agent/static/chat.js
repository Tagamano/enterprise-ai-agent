const select = selector => document.querySelector(selector);
const form = select("form");
const question = select("#question");
const answer = select("#answer");
const error = select("#error");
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
    }
  };
}

form.onsubmit = async event => {
  event.preventDefault();
  if (send.disabled) return;
  const prompt = question.value.trim();
  error.hidden = true;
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
