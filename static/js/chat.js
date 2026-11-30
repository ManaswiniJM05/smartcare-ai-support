const chatBox = document.getElementById('chatBox');
const chatForm = document.getElementById('chatForm');
const questionInput = document.getElementById('questionInput');
const typing = document.getElementById('typing');
const relatedBox = document.getElementById('relatedBox');
let lastBotMessageId = null;
let escalated = false;

function scrollToBottom() {
    chatBox.scrollTop = chatBox.scrollHeight;
}

function addMessage(role, content, messageId) {
    const div = document.createElement('div');
    const cls = role === 'customer' ? 'msg-user' : (role === 'staff' ? 'msg-staff' : 'msg-bot');
    div.className = 'msg ' + cls;

    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'customer' ? '👤' : (role === 'staff' ? '🧑‍💼' : '🤖');
    div.appendChild(avatar);

    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    bubble.textContent = content;
    div.appendChild(bubble);

    if (role === 'bot' && messageId) {
        lastBotMessageId = messageId;
        const fb = document.createElement('div');
        fb.className = 'feedback-btns';
        fb.innerHTML = `
            <button type="button" data-rating="1" title="Helpful">👍 Helpful</button>
            <button type="button" data-rating="-1" title="Not helpful">👎 Not helpful</button>
            <button type="button" id="escBtn" class="btn-escalate">🙋 Talk to human</button>`;
        bubble.appendChild(fb);
        fb.querySelectorAll('button[data-rating]').forEach(btn => {
            btn.addEventListener('click', () => sendFeedback(messageId, parseInt(btn.dataset.rating), fb));
        });
        fb.querySelector('#escBtn').addEventListener('click', () => escalate(content));
    }
    chatBox.insertBefore(div, typing);
    scrollToBottom();
}

function sendFeedback(messageId, rating, container) {
    let comment = '';
    if (rating === -1) {
        comment = prompt('What went wrong? (optional)') || '';
    }
    fetch('/api/feedback', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({message_id: messageId, rating, comment})
    }).then(() => {
        container.querySelectorAll('button[data-rating]').forEach(b => b.classList.remove('active-up', 'active-down'));
        const btn = container.querySelector(`button[data-rating="${rating}"]`);
        btn.classList.add(rating === 1 ? 'active-up' : 'active-down');
    });
}

function escalate(question) {
    if (escalated) { alert('Already escalated — our team will respond soon.'); return; }
    if (!confirm('Connect you with a human support agent?')) return;
    fetch('/api/escalate', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({question})
    }).then(r => r.json()).then(data => {
        if (data.ok) {
            escalated = true;
            addMessage('bot', 'Your request has been sent to our support team. Someone will get back to you shortly.');
        }
    });
}

function showRelated(questions) {
    relatedBox.innerHTML = '';
    (questions || []).forEach(q => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'related-question';
        btn.textContent = q;
        btn.addEventListener('click', () => { questionInput.value = q; chatForm.requestSubmit(); });
        relatedBox.appendChild(btn);
    });
}

chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const question = questionInput.value.trim();
    if (!question) return;
    addMessage('customer', question);
    questionInput.value = '';
    typing.classList.remove('d-none');
    scrollToBottom();
    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({question})
        });
        const data = await res.json();
        addMessage('bot', data.answer, data.message_id);
        showRelated(data.related);
    } catch (err) {
        addMessage('bot', 'Sorry, something went wrong. Please try again.');
    } finally {
        typing.classList.add('d-none');
        scrollToBottom();
    }
});

document.getElementById('newChatBtn').addEventListener('click', async () => {
    if (!confirm('Start a new conversation? Current chat will remain saved.')) return;
    await fetch('/api/new_chat', {method: 'POST'});
    location.reload();
});

document.getElementById('escalateBtn').addEventListener('click', () => {
    escalate(questionInput.value || 'General support request');
});

scrollToBottom();
