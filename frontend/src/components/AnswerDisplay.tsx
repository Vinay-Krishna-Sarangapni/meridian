"use client";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface Source {
  filename: string;
  page: number | null;
  similarity: number;
  excerpt: string;
}

interface Props {
  answer: string;
  sources: Source[];
  isStreaming: boolean;
  error: string | null;
}

export default function AnswerDisplay({ answer, sources, isStreaming, error }: Props) {
  if (!answer && !isStreaming && !error) return null;

  if (error) {
    return (
      <div className="bg-red-950 border border-red-800 rounded-lg p-4">
        <p className="text-red-400 text-sm">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Answer */}
      <div className="bg-gray-900 rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wide">
            Answer
          </h2>
          {isStreaming && (
            <span className="text-xs text-blue-400 animate-pulse">● Generating…</span>
          )}
        </div>
        <div className="prose prose-invert prose-sm max-w-none">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{answer || ""}</ReactMarkdown>
          {isStreaming && !answer && (
            <div className="flex space-x-1">
              <span
                className="w-2 h-2 bg-gray-500 rounded-full animate-bounce"
                style={{ animationDelay: "0ms" }}
              />
              <span
                className="w-2 h-2 bg-gray-500 rounded-full animate-bounce"
                style={{ animationDelay: "150ms" }}
              />
              <span
                className="w-2 h-2 bg-gray-500 rounded-full animate-bounce"
                style={{ animationDelay: "300ms" }}
              />
            </div>
          )}
        </div>
      </div>

      {/* Sources */}
      {sources.length > 0 && (
        <div className="bg-gray-900 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wide mb-3">
            Sources ({sources.length})
          </h2>
          <div className="space-y-3">
            {sources.map((source, i) => (
              <div key={i} className="border border-gray-800 rounded-md p-3">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-medium text-blue-400 truncate">
                    {source.filename}
                    {source.page && (
                      <span className="text-gray-500"> · p.{source.page}</span>
                    )}
                  </span>
                  <span className="text-xs text-gray-500 ml-2 shrink-0">
                    {Math.round(source.similarity * 100)}% match
                  </span>
                </div>
                <p className="text-xs text-gray-500 line-clamp-2">{source.excerpt}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
