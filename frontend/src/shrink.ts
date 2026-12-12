// Shrinks a photo in the browser so it fits the upload limit.
// Doodlify makes its videos at most 1280 px wide, so scaling down to that loses nothing.

const MAX_SIDE = 1280;

function toJpeg(canvas: HTMLCanvasElement, quality: number): Promise<Blob | null> {
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
}

export async function shrinkPhoto(file: File, maxBytes: number): Promise<File> {
  if (file.size <= maxBytes) return file;

  // "from-image" applies the phone's rotation, so the photo is not sideways.
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  const longest = Math.max(bitmap.width, bitmap.height);
  let side = Math.min(MAX_SIDE, longest);
  let quality = 0.9;

  try {
    while (side >= 400) {
      const scale = side / longest;
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(bitmap.width * scale);
      canvas.height = Math.round(bitmap.height * scale);
      canvas.getContext("2d")!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);

      const blob = await toJpeg(canvas, quality);
      if (blob && blob.size <= maxBytes) {
        const name = file.name.replace(/\.[^.]+$/, "") + ".jpg";
        return new File([blob], name, { type: "image/jpeg" });
      }
      // Lower the quality a little first, then the size.
      if (quality > 0.65) quality -= 0.1;
      else side = Math.round(side * 0.8);
    }
  } finally {
    bitmap.close();
  }
  throw new Error("This photo can't be made small enough. Please try another one.");
}
