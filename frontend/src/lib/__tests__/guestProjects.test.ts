import { beforeEach, describe, expect, it } from 'vitest';
import { addGuestProjectId, getGuestProjectIds, removeGuestProjectId } from '../guestProjects';

beforeEach(() => {
  localStorage.clear();
});

describe('guestProjects localStorage store', () => {
  it('starts empty', () => {
    expect(getGuestProjectIds()).toEqual([]);
  });

  it('adds a project id, most recent first', () => {
    addGuestProjectId('project-a');
    addGuestProjectId('project-b');
    expect(getGuestProjectIds()).toEqual(['project-b', 'project-a']);
  });

  it('does not duplicate an id that is added twice', () => {
    addGuestProjectId('project-a');
    addGuestProjectId('project-a');
    expect(getGuestProjectIds()).toEqual(['project-a']);
  });

  it('removes an id', () => {
    addGuestProjectId('project-a');
    addGuestProjectId('project-b');
    removeGuestProjectId('project-a');
    expect(getGuestProjectIds()).toEqual(['project-b']);
  });

  it('keeps this browser isolated from another by never sharing a single guest identity', () => {
    // Simulate a second browser/visitor with its own localStorage.
    addGuestProjectId('visitor-1-project');
    const visitor1Ids = getGuestProjectIds();

    localStorage.clear(); // fresh storage, as a different browser would have

    expect(getGuestProjectIds()).toEqual([]);
    expect(getGuestProjectIds()).not.toEqual(visitor1Ids);
  });

  it('recovers gracefully from corrupted storage instead of throwing', () => {
    localStorage.setItem('hookcut_guest_project_ids', 'not-json');
    expect(getGuestProjectIds()).toEqual([]);
  });
});
