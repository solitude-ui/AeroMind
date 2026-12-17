import React, { useEffect, useRef, useState } from 'react';
import {
  Send,
  Sparkles,
  ChevronDown,
  ChevronUp,
  BookOpen,
  RotateCcw,
  Wrench,
} from 'lucide-react';
import { ChatMessage, Flight, RagSource } from '../types';
import { MarkdownRenderer } from './MarkdownRenderer';

interface AssistantPanelProps {
  messages: ChatMessage[];
  sessionId: string;
  isLoading: boolean;
  selectedFlight: Flight | null;
  focusTrigger: number;
  onSendMessage: (text: string) => void;
  onResetSession: () => void;
}

const SAMPLE_PROMPTS = [
  'What is the baggage allowance?',
  'Check delay risk for this route',
  'Explain refund & cancellation policy',
];

const SourceCitationBadge: React.FC<{ source: RagSource }> = ({ source }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl border border-slate-200 bg-[#F8FAFC] text-[11px]">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex w-full items-center justify-between gap-2 px-2.5 py-1.5 text-left font-medium text-slate-700 transition hover:text-[#0F6B5D]"
      >
        <span className="flex items-center gap-1.5 truncate">
          <BookOpen className="h-3 w-3 shrink-0 text-[#0F6B5D]" />
          <span className="truncate">{source.title}</span>
        </span>
        <span className="flex shrink-0 items-center gap-1 text-[10px] text-slate-400">
          <span>{Math.round(source.score * 100)}%</span>
          {expanded ? (
            <ChevronUp className="h-3 w-3" />
          ) : (
            <ChevronDown className="h-3 w-3" />
          )}
        </span>
      </button>

      {expanded && (
        <div className="border-t border-slate-200/80 px-2.5 py-2 text-[11px] leading-relaxed text-slate-600">
          <div className="mb-0.5 font-semibold text-slate-700">{source.section}</div>
          <p>{source.snippet}</p>
        </div>
      )}
    </div>
  );
};

export const AssistantPanel: React.FC<AssistantPanelProps> = ({
  messages,
  sessionId,
  isLoading,
  selectedFlight,
  focusTrigger,
  onSendMessage,
  onResetSession,
}) => {
  const [input, setInput] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (focusTrigger > 0) {
      inputRef.current?.focus();
    }
  }, [focusTrigger]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading) return;
    setInput('');
    onSendMessage(trimmed);
  };

  const lastMessage = messages[messages.length - 1];
  const isStreaming =
    isLoading &&
    lastMessage?.role === 'assistant' &&
    lastMessage.content.trim().length > 0;

  return (
    <div className="flex h-full flex-col">
      {/* Session Header */}
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
        <div className="flex min-w-0 items-center gap-1.5 text-[11px] text-slate-500">
          <Sparkles className="h-3.5 w-3.5 text-[#0F6B5D]" />
          <span>
            Context:{' '}
            <strong className="font-semibold text-slate-700">
              {selectedFlight
                ? `${selectedFlight.flightNumber} (${selectedFlight.departureIata}→${selectedFlight.arrivalIata})`
                : 'General Travel'}
            </strong>
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span
            title={`Session ID: ${sessionId}`}
            className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-500"
          >
            {sessionId.slice(0, 10)}
          </span>
          <button
            type="button"
            onClick={onResetSession}
            title="New chat session"
            className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Chat Messages */}
      <div className="thin-scrollbar flex-1 space-y-3 overflow-y-auto p-4">
        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          return (
            <div
              key={msg.id}
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 ${
                  isUser
                    ? 'bg-[#0F6B5D] text-xs leading-relaxed text-white'
                    : 'border border-slate-200/80 bg-[#F8FAFC] text-slate-800'
                }`}
              >
                {isUser ? (
                  <p>{msg.content}</p>
                ) : (
                  <>
                    <MarkdownRenderer content={msg.content} />
                    {isStreaming && msg.id === lastMessage?.id && (
                      <span className="ml-0.5 inline-block animate-pulse text-[#0F6B5D]">
                        ▍
                      </span>
                    )}
                  </>
                )}
              </div>

              {/* Agent Tools Used Badges */}
              {!isUser && msg.toolsUsed && msg.toolsUsed.length > 0 && (
                <div className="mt-1.5 flex max-w-[90%] flex-wrap gap-1">
                  {msg.toolsUsed.map((tool) => (
                    <span
                      key={tool}
                      className="inline-flex items-center gap-1 rounded-md border border-[#B8DDD6] bg-[#E6F2F0]/60 px-2 py-0.5 font-mono text-[10px] font-medium text-[#0F6B5D]"
                    >
                      <Wrench className="h-2.5 w-2.5" />
                      {tool}
                    </span>
                  ))}
                </div>
              )}

              {/* Expandable RAG Source Citation Badges */}
              {!isUser && msg.sources && msg.sources.length > 0 && (
                <div className="mt-1.5 w-[90%] space-y-1">
                  {msg.sources.map((src) => (
                    <SourceCitationBadge key={src.id} source={src} />
                  ))}
                </div>
              )}

              <span className="mt-1 px-1 text-[10px] text-slate-400">
                {msg.timestamp}
              </span>
            </div>
          );
        })}

        {/* Loading Skeleton */}
        {isLoading && !isStreaming && (
          <div className="max-w-[85%] space-y-2 rounded-2xl border border-slate-200/80 bg-[#F8FAFC] p-3.5">
            <div className="h-2.5 w-2/3 animate-pulse rounded bg-slate-200" />
            <div className="h-2.5 w-full animate-pulse rounded bg-slate-200" />
            <div className="h-2.5 w-4/5 animate-pulse rounded bg-slate-200" />
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Sample Prompt Chips & Input */}
      <div className="border-t border-slate-200/80 bg-white p-3">
        <div className="thin-scrollbar mb-2.5 flex gap-1.5 overflow-x-auto pb-1">
          {SAMPLE_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={isLoading}
              onClick={() => onSendMessage(prompt)}
              className="shrink-0 rounded-full border border-[#B8DDD6] bg-[#E6F2F0]/60 px-2.5 py-1 text-[11px] font-medium text-[#0F6B5D] transition hover:bg-[#E6F2F0] disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about baggage, delays, or refunds..."
            className="min-w-0 flex-1 rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-xs text-slate-900 outline-none transition focus:border-[#0F6B5D] focus:bg-white"
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            aria-label="Send message"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#0F6B5D] text-white transition hover:bg-[#0C574B] disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
};
