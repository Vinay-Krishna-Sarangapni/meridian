"use client";
import { useState } from "react";

interface Props {
  onSubmit: (query: string) => void;
  isLoading: boolean;
}

const EXAMPLE_QUERIES = [
  "What are the main conclusions of this document?",
  "Summarize the key findings",
  "What methodology was used?",
];

export default function QueryInput({ onSubmit, isLoading }: Props) {
  const [query, setQuery] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim() && !isLoading) {
      onSubmit(query.trim());
    }
  };

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wide mb-3">
        Ask a Question
      </h2>
      <form onSubmit={handleSubmit} className="space-y-3">
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSubmit(e as unknown as React.FormEvent);
            }
          }}
          placeholder="Ask anything about your uploaded documents..."
          rows={3}
          className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-gray-100 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
          disabled={isLoading}
        />
        <div className="flex items-center justify-between">
          <div className="flex flex-wrap gap-2">
            {EXAMPLE_QUERIES.map((eq) => (
              <button
                key={eq}
                type="button"
                onClick={() => setQuery(eq)}
                className="text-xs text-gray-500 hover:text-gray-300 border border-gray-700 hover:border-gray-600 rounded px-2 py-1 transition-colors"
              >
                {eq.length > 30 ? eq.slice(0, 30) + "…" : eq}
              </button>
            ))}
          </div>
          <button
            type="submit"
            disabled={!query.trim() || isLoading}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed text-white font-medium px-4 py-2 rounded-md text-sm transition-colors"
          >
            {isLoading ? "Researching…" : "Ask"}
          </button>
        </div>
      </form>
    </div>
  );
}
