"use client";
import { useState } from "react";
import PDFUploader from "@/components/PDFUploader";
import QueryInput from "@/components/QueryInput";
import AnswerDisplay from "@/components/AnswerDisplay";
import { useStreamingAnswer } from "@/hooks/useStreamingAnswer";

export default function Home() {
  const [uploadedDocs, setUploadedDocs] = useState<
    Array<{ id: string; filename: string; total_chunks: number }>
  >([]);
  const { answer, sources, isStreaming, error, askQuestion } = useStreamingAnswer();

  return (
    <main className="min-h-screen p-6 max-w-7xl mx-auto">
      <header className="mb-8">
        <h1 className="text-3xl font-bold text-white">Meridian</h1>
        <p className="text-gray-400 mt-1">Autonomous Research &amp; Synthesis Engine</p>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Document Management */}
        <div className="space-y-4">
          <PDFUploader
            onUploadSuccess={(doc) => setUploadedDocs((prev) => [doc, ...prev])}
          />

          {uploadedDocs.length > 0 && (
            <div className="bg-gray-900 rounded-lg p-4">
              <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wide mb-3">
                Uploaded Documents
              </h2>
              <ul className="space-y-2">
                {uploadedDocs.map((doc) => (
                  <li key={doc.id} className="flex items-center justify-between text-sm">
                    <span className="text-gray-200 truncate">{doc.filename}</span>
                    <span className="text-gray-500 ml-2 shrink-0">
                      {doc.total_chunks} chunks
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Right: Query + Answer */}
        <div className="space-y-4">
          <QueryInput onSubmit={askQuestion} isLoading={isStreaming} />
          {(answer || isStreaming || error) && (
            <AnswerDisplay
              answer={answer}
              sources={sources}
              isStreaming={isStreaming}
              error={error}
            />
          )}
        </div>
      </div>
    </main>
  );
}
