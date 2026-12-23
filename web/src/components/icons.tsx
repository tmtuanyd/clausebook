import type { ReactNode } from "react";

function icon(paths: ReactNode) {
  return function Icon({ className = "size-4" }: { className?: string }) {
    return (
      <svg
        viewBox="0 0 16 16"
        className={`shrink-0 ${className}`}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {paths}
      </svg>
    );
  };
}

export const PreviousIcon = icon(<path d="M10 3 5 8l5 5" />);
export const NextIcon = icon(<path d="m6 3 5 5-5 5" />);
export const CloseIcon = icon(<path d="m4 4 8 8M12 4l-8 8" />);
export const OpenIcon = icon(<path d="M9 3h4v4M13 3 7.5 8.5M6 4H3v9h9v-3" />);
export const CheckIcon = icon(<path d="m3 8.5 3.2 3.2L13 4.6" />);
export const EditIcon = icon(<path d="M10.8 3.2a1.4 1.4 0 0 1 2 2L6 12l-3 1 1-3z" />);
export const TrashIcon = icon(<path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5 5 13h6l.5-8.5" />);
export const UploadIcon = icon(<path d="M8 10.5V3m0 0L5 6m3-3 3 3M3 10v3h10v-3" />);
export const StopIcon = icon(
  <rect x="4.5" y="4.5" width="7" height="7" rx="1" fill="currentColor" />,
);
export const ThemeIcon = icon(
  <>
    <circle cx="8" cy="8" r="5.2" />
    <path d="M8 2.8a5.2 5.2 0 0 1 0 10.4z" fill="currentColor" stroke="none" />
  </>,
);
