const STORAGE_KEY = 'hookcut_guest_project_ids';
const MAX_TRACKED_PROJECTS = 50;

export function getGuestProjectIds(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((id) => typeof id === 'string') : [];
  } catch {
    return [];
  }
}

export function addGuestProjectId(id: string): void {
  try {
    const existing = getGuestProjectIds().filter((existingId) => existingId !== id);
    const updated = [id, ...existing].slice(0, MAX_TRACKED_PROJECTS);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  } catch {
    // localStorage may be unavailable (private browsing, quota); the project
    // still exists server-side, it just won't reappear on this device.
  }
}

export function removeGuestProjectId(id: string): void {
  try {
    const updated = getGuestProjectIds().filter((existingId) => existingId !== id);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  } catch {
    // Ignore storage errors on removal.
  }
}
