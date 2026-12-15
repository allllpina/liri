import { useState } from "react";

interface Props {
  tags: string[];
  onChange: (tags: string[]) => void;
}

/** Tag list with an input: Enter adds a tag, the × removes one. */
export default function TagInput({ tags, onChange }: Props) {
  const [input, setInput] = useState("");

  const handleKeyDown = (e: React.KeyboardEvent) => {
    const tag = input.trim();
    if (e.key !== "Enter" || !tag) return;
    e.preventDefault();
    if (!tags.includes(tag)) onChange([...tags, tag]);
    setInput("");
  };

  return (
    <div>
      {tags.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-2">
          {tags.map((tag) => (
            <span
              key={tag}
              className="bg-blue-50 text-blue-600 px-2 py-1 rounded text-xs flex items-center gap-1"
            >
              #{tag}
              <button
                type="button"
                aria-label={`Remove tag ${tag}`}
                onClick={() => onChange(tags.filter((t) => t !== tag))}
                className="hover:text-red-500"
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}
      <input
        className="w-full px-3 py-2 border rounded-lg focus:ring-[#1B5448] outline-none text-sm"
        placeholder="Type & Enter"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={handleKeyDown}
      />
    </div>
  );
}
