import type { AttachmentRead } from "@/app/openapi-client/types.gen";

export function uploadImage(url: string, body: FormData, progress: (percent: number) => void, processing: () => void): Promise<AttachmentRead> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", url);
    request.timeout = 120000;
    request.upload.onprogress = event => {
      if (event.lengthComputable) progress(Math.min(100, Math.round(event.loaded / event.total * 100)));
    };
    request.upload.onload = processing;
    request.onerror = () => reject(new Error("Upload connection failed. Check your connection and try again."));
    request.ontimeout = () => reject(new Error("Upload timed out. Please try again."));
    request.onload = () => {
      try {
        const result = JSON.parse(request.responseText);
        if (request.status < 200 || request.status >= 300) throw new Error(typeof result.detail === "string" ? result.detail : result.message || "Image upload failed.");
        if (!result.id || !result.secure_url || result.provider !== "imagekit") throw new Error("The upload response was incomplete. Please try again.");
        resolve(result);
      } catch (error) { reject(error instanceof Error ? error : new Error("Image upload failed.")); }
    };
    request.send(body);
  });
}
