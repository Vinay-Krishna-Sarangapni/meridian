"use client";
import { useCallback, useState } from "react";

interface UploadedDoc {
  id: string;
  filename: string;
  total_chunks: number;
}

interface Props {
  onUploadSuccess: (doc: UploadedDoc) => void;
}

export default function PDFUploader({ onUploadSuccess }: Props) {
  const [isDragging, setIsDragging] = useState(false);
  const [status, setStatus] = useState<"idle" | "uploading" | "success" | "error">("idle");
  const [message, setMessage] = useState("");

  const uploadFile = useCallback(
    async (file: File) => {
      if (!file.name.endsWith(".pdf")) {
        setStatus("error");
        setMessage("Only PDF files are supported");
        return;
      }

      setStatus("uploading");
      setMessage(`Uploading ${file.name}...`);

      const formData = new FormData();
      formData.append("file", file);

      try {
        const res = await fetch("/api/documents/upload", {
          method: "POST",
          body: formData,
        });

        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || "Upload failed");
        }

        const doc = await res.json();
        setStatus("success");
        setMessage(`Uploaded — ${doc.total_chunks} chunks indexed`);
        onUploadSuccess(doc);
      } catch (err) {
        setStatus("error");
        setMessage(err instanceof Error ? err.message : "Upload failed");
      }
    },
    [onUploadSuccess],
  );

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) uploadFile(file);
    },
    [uploadFile],
  );

  const handleFileInput = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) uploadFile(file);
      e.target.value = "";
    },
    [uploadFile],
  );

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={handleDrop}
      className={`relative border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
        isDragging
          ? "border-blue-500 bg-blue-500/10"
          : "border-gray-700 hover:border-gray-600 bg-gray-900"
      }`}
    >
      <input
        type="file"
        accept=".pdf"
        onChange={handleFileInput}
        className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
      />
      <div className="space-y-2 pointer-events-none">
        <div className="text-4xl">📄</div>
        <p className="text-gray-300 font-medium">Drop a PDF here or click to browse</p>
        <p className="text-gray-500 text-sm">PDFs will be chunked and indexed for search</p>
        {status !== "idle" && (
          <p
            className={`text-sm font-medium mt-2 ${
              status === "uploading"
                ? "text-yellow-400"
                : status === "success"
                  ? "text-green-400"
                  : "text-red-400"
            }`}
          >
            {status === "uploading" && "⏳ "}
            {status === "success" && "✓ "}
            {status === "error" && "✗ "}
            {message}
          </p>
        )}
      </div>
    </div>
  );
}
