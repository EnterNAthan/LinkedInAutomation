document.addEventListener("DOMContentLoaded", () => {
  chrome.runtime.sendMessage({ type: "get_status" }, (response) => {
    const dot = document.getElementById("statusDot");
    const text = document.getElementById("statusText");

    if (response && response.connected) {
      dot.classList.add("connected");
      text.textContent = "Connected to backend";
    } else {
      dot.classList.add("disconnected");
      text.textContent = "Backend not connected";
    }
  });
});
