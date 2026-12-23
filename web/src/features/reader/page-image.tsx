"use client";

import { useEffect, useRef } from "react";

import type { OpenPdf } from "./pdf";

/** A higher ratio costs much memory and is hard to see on text. */
const MAX_PIXEL_RATIO = 2;

/** One page drawn to a canvas, with its text on top so that it can be selected and read aloud. */
export function PageImage({ pdf, number, width }: { pdf: OpenPdf; number: number; width: number }) {
  const holder = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let isCurrent = true;
    let cancel: (() => void) | undefined;

    async function draw() {
      const [pdfjs, page] = await Promise.all([import("pdfjs-dist"), pdf.document.getPage(number)]);
      if (!isCurrent) return;
      const scale = width / page.getViewport({ scale: 1 }).width;
      const ratio = Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO);
      const pixels = page.getViewport({ scale: scale * ratio });
      const canvas = document.createElement("canvas");
      canvas.width = Math.floor(pixels.width);
      canvas.height = Math.floor(pixels.height);
      canvas.className = "absolute inset-0 size-full";

      const text = document.createElement("div");
      text.className = "textLayer";
      text.style.setProperty("--total-scale-factor", String(scale));
      const layer = new pdfjs.TextLayer({
        textContentSource: page.streamTextContent(),
        container: text,
        viewport: page.getViewport({ scale }),
      });
      const image = page.render({ canvas, viewport: pixels });
      cancel = () => {
        image.cancel();
        layer.cancel();
      };
      await Promise.all([image.promise, layer.render()]);
      // The old picture stays until the new one is complete, so resizing does not flash.
      if (isCurrent) holder.current?.replaceChildren(canvas, text);
    }

    draw().catch((error: unknown) => {
      // Cancelling rejects both promises. That is expected.
      if (isCurrent) console.error(`Page ${number} could not be drawn`, error);
    });
    return () => {
      isCurrent = false;
      cancel?.();
    };
  }, [pdf, number, width]);

  return <div ref={holder} className="absolute inset-0" />;
}
