import { useRef, useState } from "react";
import type { DragEvent } from "react";
import { useTranslation } from "react-i18next";
import { Camera, FolderOpen, UploadCloud } from "lucide-react";
import { Button } from "@/design-system/Button";
import { cn } from "@/design-system/cn";
import { ACCEPT_ATTR } from "@/lib/image";

interface DropZoneProps {
  onFile: (file: File) => void;
  disabled?: boolean;
}

/** Camera (primary on phones), file picker, and drag-and-drop on desktop. */
export function DropZone({ onFile, disabled }: DropZoneProps) {
  const { t } = useTranslation();
  const cameraRef = useRef<HTMLInputElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function pick(files: FileList | null) {
    const file = files?.[0];
    if (file) onFile(file);
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (!disabled) pick(event.dataTransfer.files);
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      className={cn(
        "transition-std flex flex-col items-center gap-4 rounded-card border border-dashed px-4 py-8 text-center transition-colors",
        dragging ? "border-accent bg-accent-soft" : "border-border",
      )}
    >
      <UploadCloud size={32} className="text-text-2" aria-hidden />
      <p className="hidden text-text-2 md:block">
        {dragging ? t("upload.dropActive") : t("upload.dropHere")}
      </p>
      <div className="flex flex-wrap justify-center gap-3">
        <Button
          icon={<Camera size={18} aria-hidden />}
          onClick={() => cameraRef.current?.click()}
          disabled={disabled}
          className="md:hidden"
        >
          {t("upload.takePhoto")}
        </Button>
        <Button
          variant="secondary"
          icon={<FolderOpen size={18} aria-hidden />}
          onClick={() => fileRef.current?.click()}
          disabled={disabled}
        >
          {t("upload.chooseFile")}
        </Button>
      </div>
      <p className="t-small text-text-3">{t("upload.types")}</p>
      <input
        ref={cameraRef}
        type="file"
        accept="image/*"
        capture="environment"
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          pick(e.target.files);
          e.target.value = "";
        }}
      />
      <input
        ref={fileRef}
        type="file"
        accept={ACCEPT_ATTR}
        className="sr-only"
        tabIndex={-1}
        aria-label={t("upload.chooseFile")}
        onChange={(e) => {
          pick(e.target.files);
          e.target.value = "";
        }}
      />
    </div>
  );
}
