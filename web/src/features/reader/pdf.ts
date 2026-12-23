"use client";

import type { PDFDocumentProxy } from "pdfjs-dist";
import { useEffect, useState } from "react";

export interface PageSize {
  width: number;
  height: number;
}

export interface OpenPdf {
  document: PDFDocumentProxy;
  /** At scale 1. Known for all pages, so that the scroll height is right from the start. */
  pages: PageSize[];
}

const KEPT_OPEN = 3;
/** Recently used last. An answer often goes back and forth between two contracts. */
const open = new Map<string, Promise<OpenPdf>>();

async function load(url: string): Promise<OpenPdf> {
  // Large, and not needed for the first view of the answer.
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = "/pdfjs/pdf.worker.min.mjs";
  const document = await pdfjs.getDocument({ url, standardFontDataUrl: "/pdfjs/fonts/" }).promise;
  const pages = await Promise.all(
    Array.from({ length: document.numPages }, async (_, index) => {
      const { width, height } = (await document.getPage(index + 1)).getViewport({ scale: 1 });
      return { width, height };
    }),
  );
  return { document, pages };
}

function openPdf(url: string): Promise<OpenPdf> {
  const pdf = open.get(url) ?? load(url);
  open.delete(url);
  open.set(url, pdf);
  pdf.catch(() => open.delete(url));
  for (const [oldest, unused] of open) {
    if (open.size <= KEPT_OPEN) break;
    open.delete(oldest);
    void unused.then(({ document }) => document.loadingTask.destroy()).catch(() => undefined);
  }
  return pdf;
}

export type PdfState =
  | { status: "loading" }
  | { status: "failed"; retry: () => void }
  | { status: "open"; pdf: OpenPdf };

export function usePdf(url: string): PdfState {
  const [result, setResult] = useState<{ url: string; pdf: OpenPdf | null }>();
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let isCurrent = true;
    openPdf(url).then(
      (pdf) => isCurrent && setResult({ url, pdf }),
      () => isCurrent && setResult({ url, pdf: null }),
    );
    return () => {
      isCurrent = false;
    };
  }, [url, attempt]);

  if (result?.url !== url) return { status: "loading" };
  if (result.pdf) return { status: "open", pdf: result.pdf };
  return {
    status: "failed",
    retry: () => {
      setResult(undefined);
      setAttempt((count) => count + 1);
    },
  };
}
