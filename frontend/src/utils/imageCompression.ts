export const MAX_IMAGES_PER_COMPLAINT = 3;
export const TARGET_IMAGE_BYTES = 500 * 1024; // ~500 KB pilot target
export const MAX_UPLOAD_IMAGE_BYTES = 2 * 1024 * 1024; // 2 MB hard limit
const MAX_DIMENSION_PX = 1600;
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);

export interface PreparedEvidenceImage {
  id: string;
  file: File;
  previewUrl: string;
  originalSizeBytes: number;
  compressedSizeBytes: number;
}

function loadHtmlImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('Could not decode selected image.'));
    img.src = src;
  });
}

function canvasToBlob(
  canvas: HTMLCanvasElement,
  mimeType: string,
  quality: number,
): Promise<Blob | null> {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), mimeType, quality);
  });
}

export async function compressComplaintImage(file: File): Promise<PreparedEvidenceImage> {
  if (!ALLOWED_MIME_TYPES.has(file.type)) {
    throw new Error('Only JPEG, PNG, and WEBP image files are supported.');
  }

  const objectUrl = URL.createObjectURL(file);

  // Skip canvas recompression in headless/test environments or already-small non-huge images.
  if (file.size <= TARGET_IMAGE_BYTES || typeof document === 'undefined') {
    if (file.size > MAX_UPLOAD_IMAGE_BYTES) {
      URL.revokeObjectURL(objectUrl);
      throw new Error('Image exceeds the 2 MB upload limit.');
    }
    return {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      file,
      previewUrl: objectUrl,
      originalSizeBytes: file.size,
      compressedSizeBytes: file.size,
    };
  }

  try {
    const img = await loadHtmlImage(objectUrl);
    const scale = Math.min(1, MAX_DIMENSION_PX / Math.max(img.width, img.height, 1));
    const width = Math.max(1, Math.round(img.width * scale));
    const height = Math.max(1, Math.round(img.height * scale));

    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      if (file.size > MAX_UPLOAD_IMAGE_BYTES) {
        throw new Error('Image exceeds 2 MB and canvas compression is unavailable.');
      }
      return {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        file,
        previewUrl: objectUrl,
        originalSizeBytes: file.size,
        compressedSizeBytes: file.size,
      };
    }

    ctx.drawImage(img, 0, 0, width, height);

    let compressedBlob: Blob | null = null;
    for (const quality of [0.82, 0.7, 0.58, 0.45]) {
      compressedBlob = await canvasToBlob(canvas, 'image/jpeg', quality);
      if (compressedBlob && compressedBlob.size <= TARGET_IMAGE_BYTES) {
        break;
      }
    }

    if (!compressedBlob || compressedBlob.size >= file.size) {
      if (file.size > MAX_UPLOAD_IMAGE_BYTES) {
        throw new Error('Image could not be compressed under 2 MB. Try a smaller photo.');
      }
      return {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        file,
        previewUrl: objectUrl,
        originalSizeBytes: file.size,
        compressedSizeBytes: file.size,
      };
    }

    if (compressedBlob.size > MAX_UPLOAD_IMAGE_BYTES) {
      throw new Error('Compressed image still exceeds the 2 MB limit.');
    }

    const baseName = file.name.replace(/\.[^/.]+$/, '');
    const compressedFile = new File([compressedBlob], `${baseName || 'evidence'}.jpg`, {
      type: 'image/jpeg',
      lastModified: Date.now(),
    });
    URL.revokeObjectURL(objectUrl);
    const compressedPreviewUrl = URL.createObjectURL(compressedFile);
    return {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      file: compressedFile,
      previewUrl: compressedPreviewUrl,
      originalSizeBytes: file.size,
      compressedSizeBytes: compressedFile.size,
    };
  } catch (error) {
    URL.revokeObjectURL(objectUrl);
    throw error;
  }
}

export function generateSubmissionKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID().replace(/-/g, '');
  }
  return `cp_${Date.now()}_${Math.random().toString(36).slice(2, 12)}`;
}
