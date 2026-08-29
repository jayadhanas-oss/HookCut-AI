import { describe, expect, it } from 'vitest';
import { isValidYoutubeUrl } from '../validation';

describe('isValidYoutubeUrl', () => {
  it('accepts a standard watch URL', () => {
    expect(isValidYoutubeUrl('https://www.youtube.com/watch?v=dQw4w9WgXcQ')).toBe(true);
  });

  it('accepts a youtu.be short link', () => {
    expect(isValidYoutubeUrl('https://youtu.be/dQw4w9WgXcQ')).toBe(true);
  });

  it('accepts a shorts URL', () => {
    expect(isValidYoutubeUrl('https://www.youtube.com/shorts/dQw4w9WgXcQ')).toBe(true);
  });

  it('trims surrounding whitespace before validating', () => {
    expect(isValidYoutubeUrl('  https://youtu.be/dQw4w9WgXcQ  ')).toBe(true);
  });

  it('rejects a non-YouTube URL', () => {
    expect(isValidYoutubeUrl('https://example.com/not-youtube')).toBe(false);
  });

  it('rejects an empty string', () => {
    expect(isValidYoutubeUrl('')).toBe(false);
  });

  it('rejects a malformed YouTube-ish URL', () => {
    expect(isValidYoutubeUrl('https://www.youtube.com/watch?v=')).toBe(false);
  });
});
