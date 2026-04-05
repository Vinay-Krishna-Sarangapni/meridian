import { useState, useCallback } from "react";

interface Source {
  filename: string;
  page: number | null;
  similarity: number;
  excerpt: string;
}

interface UseStreamingAnswerReturn {
  answer: string;
  sources: Source[];
  isStreaming: boolean;
  error: string | null;
  askQuestion: (query: string) => Promise<void>;
}

export function useStreamingAnswer(): UseStreamingAnswerReturn {
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const askQuestion = useCallback(async (query: string) => {
    setAnswer("");
    setSources([]);
    setError(null);
    setIsStreaming(true);

    try {
      const response = await fetch("http://localhost:8000/query/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || `Request failed: ${response.status}`);
      }

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const data = JSON.parse(line.slice(6));
            if (data.type === "sources") setSources(data.sources);
            if (data.type === "chunk") setAnswer((prev) => prev + data.content);
            if (data.type === "error") setError(data.message);
            if (data.type === "done") setIsStreaming(false);
          } catch {
            // Skip malformed lines
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "An error occurred");
    } finally {
      setIsStreaming(false);
    }
  }, []);

  return { answer, sources, isStreaming, error, askQuestion };
}
