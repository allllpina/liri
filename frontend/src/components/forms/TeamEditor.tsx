import { useState } from "react";
import { authService } from "../../api/services";
import { errorMessage } from "../../api/errors";
import { useAuth } from "../../context/useAuth";
import type { Collaborator, User } from "../../types";

type Permission = "editor" | "viewer";

interface Props {
  collaborators: Collaborator[];
  onChange: (collaborators: Collaborator[]) => void;
}

/** Look up users by id, give them a job title, a rate and a permission. */
export default function TeamEditor({ collaborators, onChange }: Props) {
  const { user: currentUser } = useAuth();

  const [userId, setUserId] = useState("");
  const [foundUser, setFoundUser] = useState<User | null>(null);
  const [jobTitle, setJobTitle] = useState("");
  const [rate, setRate] = useState("");
  const [permission, setPermission] = useState<Permission>("editor");
  const [searchError, setSearchError] = useState("");

  const verifyUser = async () => {
    setSearchError("");
    setFoundUser(null);
    if (!userId) return;

    const id = parseInt(userId);
    if (isNaN(id)) return setSearchError("ID must be a number");
    if (currentUser?.id === id)
      return setSearchError("You are the owner, no need to add yourself.");
    if (collaborators.some((c) => c.user_id === id))
      return setSearchError("User already in the team.");

    try {
      const { data } = await authService.getUserById(id);
      setFoundUser(data);
    } catch (err) {
      setSearchError(errorMessage(err, "User not found (check ID)"));
    }
  };

  const addMember = () => {
    if (!foundUser || !jobTitle || !rate) return;
    onChange([
      ...collaborators,
      {
        user_id: foundUser.id,
        role: jobTitle,
        hourly_rate: parseFloat(rate) || 0,
        permission,
      },
    ]);
    setUserId("");
    setFoundUser(null);
    setJobTitle("");
    setRate("");
    setPermission("editor");
  };

  const setMemberPermission = (id: number, value: Permission) =>
    onChange(
      collaborators.map((m) =>
        m.user_id === id ? { ...m, permission: value } : m,
      ),
    );

  const removeMember = (id: number) =>
    onChange(collaborators.filter((c) => c.user_id !== id));

  return (
    <div className="border-t border-gray-200 pt-4">
      <h3 className="text-sm font-bold text-gray-700 mb-3">Team</h3>

      <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 space-y-3 mb-4">
        <div className="flex gap-2">
          <input
            className="flex-1 px-3 py-2 border rounded text-sm outline-none focus:border-[#1B5448]"
            placeholder="User ID (e.g. 5)"
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
          />
          <button
            type="button"
            onClick={() => void verifyUser()}
            className="bg-white border border-gray-300 text-gray-700 px-3 py-2 rounded text-sm hover:bg-gray-50 font-medium"
          >
            Verify
          </button>
        </div>
        {searchError && <div className="text-xs text-red-500">{searchError}</div>}

        {foundUser && (
          <div>
            <div className="text-xs text-green-700 mb-2">
              ✅ Found: <b>{foundUser.username}</b> ({foundUser.email})
            </div>
            <div className="grid grid-cols-3 gap-2 mb-2">
              <input
                placeholder="Role (e.g. Developer)"
                className="px-3 py-2 border rounded text-sm outline-none"
                value={jobTitle}
                onChange={(e) => setJobTitle(e.target.value)}
              />
              <input
                type="number"
                placeholder="Rate ($/h)"
                className="px-3 py-2 border rounded text-sm outline-none"
                value={rate}
                onChange={(e) => setRate(e.target.value)}
              />
              <select
                value={permission}
                onChange={(e) => setPermission(e.target.value as Permission)}
                className="px-3 py-2 border rounded text-sm outline-none bg-white"
              >
                <option value="editor">Editor</option>
                <option value="viewer">Viewer</option>
              </select>
            </div>
            <button
              type="button"
              onClick={addMember}
              disabled={!jobTitle || !rate}
              className="w-full bg-[#1B5448] text-white py-1.5 rounded text-sm disabled:opacity-50 hover:bg-[#154238]"
            >
              Add to Team
            </button>
          </div>
        )}
      </div>

      <div className="space-y-2">
        {collaborators.map((c) => (
          <div
            key={c.user_id}
            className="flex justify-between items-center bg-white p-2 rounded border border-gray-200 text-sm shadow-sm"
          >
            <div className="flex items-center gap-2">
              <div className="h-6 w-6 rounded-full bg-gray-200 flex items-center justify-center text-[10px] font-bold">
                {c.user_id}
              </div>
              <div>
                <span className="font-medium text-gray-800 block">{c.role}</span>
                {c.hourly_rate != null && (
                  <span className="text-xs text-green-600">
                    ${c.hourly_rate}/h
                  </span>
                )}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={c.permission ?? "editor"}
                onChange={(e) =>
                  setMemberPermission(c.user_id, e.target.value as Permission)
                }
                className="text-xs border rounded px-1 py-0.5 bg-white"
              >
                <option value="editor">Editor</option>
                <option value="viewer">Viewer</option>
              </select>
              <button
                type="button"
                aria-label="Remove member"
                onClick={() => removeMember(c.user_id)}
                className="text-gray-400 hover:text-red-500 p-1 rounded transition"
              >
                ✕
              </button>
            </div>
          </div>
        ))}
        {collaborators.length === 0 && (
          <p className="text-xs text-gray-400 italic">No team members</p>
        )}
      </div>
    </div>
  );
}
