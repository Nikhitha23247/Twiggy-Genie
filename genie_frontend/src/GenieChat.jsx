
import { useState, useRef, useEffect } from "react";
import "./GenieChat.css";

const API_BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const GENIE_API = `${API_BASE}/api/genie/chat/stream`;

function GenieChat({ token, onCartChange }) {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm Twiggy Genie. Tell me what you'd like to eat, and I'll help you find and order food.",
      toolCalls: [],
    },
  ]);

  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [live, setLive] = useState({ text: "", tools: [] });
  const chatEndRef = useRef(null);
  const voiceRef = useRef(false);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    const handleOrderUpdate = (event) => {
      const update = event.detail || {};
      if (!update.order_id || !update.status) return;
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: `Live order update: ${update.order_id} is now ${update.status.replaceAll("_", " ")}.`,
          toolCalls: [],
        },
      ]);
    };
    window.addEventListener("twiggy-order-update", handleOrderUpdate);
    return () => window.removeEventListener("twiggy-order-update", handleOrderUpdate);
  }, []);

  function listen() {
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Speech) return setError("Voice input works in Chrome or Edge.");
    const recognizer = new Speech();
    recognizer.lang = "en-IN";
    recognizer.onresult = (e) => setInput(e.results[0][0].transcript);
    recognizer.onerror = () => setError("I couldn't hear that. Check microphone permission.");
    recognizer.start();
    voiceRef.current = true;
  }

  async function sendMessage(event) {
    event.preventDefault();

    const message = input.trim();

    if (!message || loading) return;

    if (!token) {
      setError("Please log in or provide an evaluation token first.");
      return;
    }

    const updatedMessages = [
      ...messages,
      {
        role: "user",
        content: message,
        toolCalls: [],
      },
    ];

    setMessages(updatedMessages);
    setInput("");
    setError("");
    setLoading(true);

    try {
      const history = updatedMessages
        .slice(1, -1)
        .map((item) => ({
          role: item.role,
          content: item.content,
        }));

      const response = await fetch(GENIE_API, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message,
          history,
        }),
      });

      if (!response.ok) {
        const failure = await response.json();
        throw new Error(failure.detail || "Genie could not process your request.");
      }

      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      let data = null;
      while (!data) {
        const { value, done } = await reader.read();
        if (done) throw new Error("The connection closed early. Please try again.");
        const events = (buffer + value).split("\n\n");
        buffer = events.pop();
        for (const raw of events) {
          const item = JSON.parse(raw.slice(6));
          if (item.type === "error") throw new Error(item.detail);
          if (item.type === "done") data = item;
          if (item.type === "text") setLive((l) => ({ ...l, text: l.text + item.text }));
          if (item.type === "tool") setLive((l) => ({ text: "", tools: [...l.tools, item.tool] }));
        }
      }

      if (voiceRef.current && data.reply) {
        window.speechSynthesis?.speak(new SpeechSynthesisUtterance(data.reply));
        voiceRef.current = false;
      }

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.reply || "I couldn't generate a response.",
          toolCalls: data.tool_calls || [],
        },
      ]);
    } catch (err) {
      setError(err.message || "Unable to connect to Twiggy Genie.");
    } finally {
      onCartChange?.();
      setLoading(false);
      setLive({ text: "", tools: [] });
    }
  }

  return (
    <section className="genie-chat-section">
      <div className="genie-chat-header">
        <div>
          <h2>✨ Chat with Twiggy Genie</h2>
          <p>Your AI-powered food ordering assistant</p>
        </div>
        <span className="genie-status">● Assistant</span>
      </div>

      <div className="genie-messages">
        {messages.map((message, index) => (
          <div
            className={`genie-message ${message.role}`}
            key={index}
          >
            <div className="genie-message-label">
              {message.role === "user" ? "You" : "Twiggy Genie"}
            </div>

            <div className="genie-message-content">
              {message.content}
            </div>

            {message.toolCalls?.length > 0 && (
              <div className="genie-tool-activity">
                <h4>⚙️ MCP Tool Activity</h4>

                {message.toolCalls.map((tool, toolIndex) => (
                  <div
                    className="genie-tool-item"
                    key={toolIndex}
                  >
                    <span className="genie-tool-icon">{tool.result?.error || tool.result?.status_code ? "!" : "✓"}</span>
                    <div>
                      <strong>{tool.tool || tool.name || "MCP Tool"}</strong>
                      <p>{tool.result?.error || (tool.result?.status_code ? `Tool returned status ${tool.result.status_code}` : "Tool executed")}</p>
                      {tool.arguments && <small>Input: {JSON.stringify(tool.arguments)}</small>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="genie-typing">
            {live.tools.length > 0 && <div>Used: {live.tools.join(", ")}</div>}
            {live.text || "Twiggy Genie is thinking..."}
          </div>
        )}

        <div ref={chatEndRef} />
      </div>

      {error && (
        <div className="genie-error">
          {error}
        </div>
      )}

      <form className="genie-input-area" onSubmit={sendMessage}>
        <input
          type="text"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Example: Find vegetarian food under ₹300 in Hyderabad"
          disabled={loading}
        />

        <button type="button" onClick={listen} disabled={loading} aria-label="Speak your order">
          🎤
        </button>

        <button type="submit" disabled={loading || !input.trim()}>
          {loading ? "Thinking..." : "Send"}
        </button>
      </form>

      <p className="genie-chat-note">
        Twiggy Genie will preview your order and ask for confirmation before placing it.
      </p>
    </section>
  );
}

export default GenieChat;
