import { useTranslation } from "react-i18next";
import type { BBox } from "@/api/types";

const CROP_HEIGHT = 56;
const PADDING = 0.25; // extra context around the box, as a share of its size

/** A crop of the bill image at the field's bounding box, so the user can compare (§5 step 11). */
export function FieldCrop({
  url,
  bbox,
  fieldLabel,
}: {
  url: string;
  bbox: BBox;
  fieldLabel: string;
}) {
  const { t } = useTranslation();
  const width = bbox.x1 - bbox.x0;
  const height = bbox.y1 - bbox.y0;
  if (width <= 0 || height <= 0 || bbox.page_width <= 0 || bbox.page_height <= 0) return null;
  const padX = width * PADDING;
  const padY = height * PADDING;
  const x0 = Math.max(0, bbox.x0 - padX);
  const y0 = Math.max(0, bbox.y0 - padY);
  const boxW = Math.min(bbox.page_width - x0, width + 2 * padX);
  const boxH = Math.min(bbox.page_height - y0, height + 2 * padY);
  const scale = CROP_HEIGHT / boxH;
  return (
    <div
      className="overflow-hidden rounded-icon border border-border bg-white"
      style={{ width: Math.min(boxW * scale, 320), height: CROP_HEIGHT, maxWidth: "100%" }}
    >
      <img
        src={url}
        alt={t("review.cropAlt", { field: fieldLabel })}
        style={{
          width: bbox.page_width * scale,
          height: bbox.page_height * scale,
          maxWidth: "none",
          transform: `translate(${-x0 * scale}px, ${-y0 * scale}px)`,
        }}
      />
    </div>
  );
}
