import type { Role } from "../types";

const RANK: Record<Role, number> = { viewer: 0, editor: 1, owner: 2 };

/**
 * Mirrors the backend permission matrix. The server enforces it; the UI only
 * hides what would be refused anyway.
 */
export const hasRole = (role: Role | undefined, minimum: Role): boolean =>
  role !== undefined && RANK[role] >= RANK[minimum];
