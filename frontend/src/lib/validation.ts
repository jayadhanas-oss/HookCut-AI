const YOUTUBE_URL_RE =
  /^https?:\/\/(www\.)?(youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/shorts\/)[\w-]{6,}/;

export function isValidYoutubeUrl(value: string): boolean {
  return YOUTUBE_URL_RE.test(value.trim());
}
