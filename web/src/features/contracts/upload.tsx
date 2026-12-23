"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type DragEvent, useState } from "react";

import { api, ApiError, unwrap } from "@/api/client";
import { capabilitiesQuery, contractsQuery } from "@/api/queries";
import type { Capabilities, Contract } from "@/api/types";
import { UploadIcon } from "@/components/icons";
import { Notice } from "@/components/notice";

/** The server's defaults, shown until it has answered. */
const usualLimits = {
  max_upload_bytes: 4_000_000,
  max_upload_pages: 60,
  upload_lifetime_hours: 24,
};

/** Also checked by the server. Here it saves sending a file that will be refused. */
function checkFile(file: File, limits: Capabilities | undefined) {
  if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
    throw new ApiError("unreadable_pdf", "Only PDF files can be added.");
  }
  if (limits && file.size > limits.max_upload_bytes) {
    throw new ApiError(
      "file_too_large",
      `This file is larger than ${limits.max_upload_bytes / 1_000_000} MB.`,
    );
  }
}

export function Upload({ onAdded }: { onAdded: (contract: Contract) => void }) {
  const client = useQueryClient();
  const { data: limits, isError: isOffline } = useQuery(capabilitiesQuery);

  const upload = useMutation({
    mutationFn: async (file: File) => {
      checkFile(file, limits);
      return unwrap(
        api.POST("/api/contracts", {
          // The schema describes a file as a string. The form sends the file itself.
          body: { file: "" },
          bodySerializer: () => {
            const form = new FormData();
            form.append("file", file);
            return form;
          },
        }),
      );
    },
    onSuccess: async (contract) => {
      await client.invalidateQueries({ queryKey: contractsQuery.queryKey });
      void client.invalidateQueries({ queryKey: ["review"] });
      onAdded(contract);
    },
  });

  if (isOffline) {
    return (
      <Notice title="Uploads are off for now">
        The service that reads contracts is not responding. The prepared contracts below can still
        be opened.
      </Notice>
    );
  }
  return (
    <div>
      <UploadField
        limits={limits}
        isReading={upload.isPending}
        onFile={(file) => upload.mutate(file)}
      />
      <div aria-live="polite" className="mt-3 empty:mt-0">
        {upload.error && <Notice tone="problem" title={upload.error.message} />}
      </div>
    </div>
  );
}

export function UploadField({
  limits = usualLimits,
  isReading,
  onFile,
}: {
  limits?: typeof usualLimits | undefined;
  isReading: boolean;
  /** Left out in the HTML that is built in advance, where nothing can be added yet. */
  onFile?: (file: File) => void;
}) {
  const [isOver, setOver] = useState(false);
  const isReady = onFile !== undefined && !isReading;

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    const [file] = event.dataTransfer.files;
    if (file && isReady) onFile(file);
  };

  return (
    <>
      <label
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`relative flex items-center gap-4 rounded-lg border border-dashed px-5 py-4 transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-pen ${
          isOver ? "border-pen bg-pen-wash" : "border-rule-strong hover:border-pen"
        }`}
      >
        <UploadIcon className={`size-6 text-pen ${isReading ? "animate-wait" : ""}`} />
        <span className="text-sm">
          <span className="block font-semibold text-pen">
            {isReading ? "Reading the contract" : "Add your own contract"}
          </span>
          <span className="block text-ink-soft">
            {isReading
              ? "Finding its clauses and their place on each page."
              : `A PDF in English with selectable text, up to ${limits.max_upload_bytes / 1_000_000} MB and ${limits.max_upload_pages} pages.`}
          </span>
        </span>
        <input
          type="file"
          accept="application/pdf,.pdf"
          disabled={!isReady}
          onChange={(event) => {
            const [file] = event.target.files ?? [];
            // Cleared so that the same file can be chosen again after a failure.
            event.target.value = "";
            if (file) onFile?.(file);
          }}
          className="absolute inset-0 cursor-pointer opacity-0"
        />
      </label>
      <p className="mt-2 text-xs text-ink-soft">
        Only this browser can see it, and it is deleted after {limits.upload_lifetime_hours} hours.
        This is a demo, so do not add anything confidential. Passages of it are sent to the model
        when you ask about it.
      </p>
    </>
  );
}
