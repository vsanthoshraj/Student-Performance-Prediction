document.addEventListener('DOMContentLoaded', () => {
  const trigger = document.getElementById('chatbotTrigger');
  const drawer = document.getElementById('chatbotDrawer');
  const closeBtn = document.getElementById('chatbotClose');
  const input = document.getElementById('chatInput');
  const sendBtn = document.getElementById('chatSend');
  const messagesContainer = document.getElementById('chatMessages');

  if (!trigger || !drawer) return;

  trigger.addEventListener('click', () => {
    drawer.classList.toggle('active');
    if (drawer.classList.contains('active')) {
      input.focus();
    }
  });

  if (closeBtn) {
    closeBtn.addEventListener('click', () => {
      drawer.classList.remove('active');
    });
  }

  function appendMessage(text, isUser = false) {
    const bubble = document.createElement('div');
    bubble.className = `chat-bubble ${isUser ? 'chat-bubble-user' : 'chat-bubble-bot'}`;
    bubble.innerText = text;
    messagesContainer.appendChild(bubble);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  async function handleSend() {
    const query = input.value.trim();
    if (!query) return;

    appendMessage(query, true);
    input.value = '';

    const typing = document.createElement('div');
    typing.className = 'chat-bubble chat-bubble-bot';
    typing.innerText = 'Analyzing student data...';
    messagesContainer.appendChild(typing);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken
        },
        body: JSON.stringify({ query: query })
      });
      const data = await response.json();
      messagesContainer.removeChild(typing);
      appendMessage(data.answer || 'No response received from assistant.');
    } catch (err) {
      messagesContainer.removeChild(typing);
      appendMessage('Unable to connect to EduSense AI Service right now.');
    }
  }

  if (sendBtn) sendBtn.addEventListener('click', handleSend);
  if (input) {
    input.addEventListener('keypress', (e) => {
      if (e.key === 'Enter') handleSend();
    });
  }
});
