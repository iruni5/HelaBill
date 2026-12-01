/**
 * Browser pre-processing for bill photos (§5 stage 1): correct EXIF orientation, re-encode as
 * JPEG (which also drops EXIF/GPS metadata) and cap the long edge at 2400 px. Turns 6–12 MB
 * phone photos into about 1 MB. PDFs are sent unchanged.
 */
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const MAX_LONG_EDGE = 2400;
export const ACCEPTED_TYPES = ["application/pdf", "image/jpeg", "image/png"] as const;
export const ACCEPT_ATTR = ".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png";

export type FileProblem = "UNSUPPORTED_TYPE" | "FILE_TOO_LARGE" | "EMPTY_FILE";

/** Client-side checks are for usability only; the API re-checks magic bytes and size. */
export function checkFile(file: File): FileProblem | null {
  if (file.size === 0) return "EMPTY_FILE";
  const byName = /\.(pdf|jpe?g|png)$/i.test(file.name);
  const byType = (ACCEPTED_TYPES as readonly string[]).includes(file.type);
  if (!byName && !byType) return "UNSUPPORTED_TYPE";
  if (file.size > MAX_UPLOAD_BYTES) return "FILE_TOO_LARGE";
  return null;
}

export function scaledSize(width: number, height: number, maxEdge = MAX_LONG_EDGE) {
  const longEdge = Math.max(width, height);
  if (longEdge <= maxEdge) return { width, height };
  const ratio = maxEdge / longEdge;
  return { width: Math.round(width * ratio), height: Math.round(height * ratio) };
}

/** Returns a JPEG File ready to upload, or the original file if it is a PDF or can't be decoded. */
export async function prepareForUpload(file: File): Promise<File> {
  const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name);
  if (isPdf || typeof createImageBitmap !== "function") return file;
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const { width, height } = scaledSize(bitmap.width, bitmap.height);
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) return file;
    context.drawImage(bitmap, 0, 0, width, height);
    bitmap.close();
    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", 0.88),
    );
    if (!blob) return file;
    const name = file.name.replace(/\.(png|jpe?g)$/i, "") + ".jpg";
    return new File([blob], name, { type: "image/jpeg" });
  } catch {
    return file;
  }
}
