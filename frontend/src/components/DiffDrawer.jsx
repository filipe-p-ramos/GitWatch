import React from "react";
import { X } from "lucide-react";

function classifyDiffLine(line) {
  if (line.startsWith("+++") || line.startsWith("---") || line.startsWith("diff ") || line.startsWith("index ")) {
    return "meta";
  }
  if (line.startsWith("@@")) return "hunk";
  if (line.startsWith("+")) return "add";
  if (line.startsWith("-")) return "del";
  return "";
}

export default function DiffDrawer({ diffState, onClose }) {
  if (!diffState) return null;
  const lines = (diffState.text || "").split("\n");

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <span className="drawer-title">
            {diffState.repoName} — {diffState.filePath || "Diff completo"}
          </span>
          <button className="icon-btn" onClick={onClose} title="Fechar">
            <X size={15} />
          </button>
        </div>
        <div className="drawer-body" style={{ padding: "6px 0" }}>
          {diffState.loading ? (
            <div className="empty-state">
              <p>Carregando diff...</p>
            </div>
          ) : !diffState.text ? (
            <div className="empty-state">
              <p>Nenhuma diferença textual para exibir.</p>
            </div>
          ) : (
            <div className="diff-view">
              {lines.map((line, i) => (
                <div key={i} className={`diff-line ${classifyDiffLine(line)}`}>
                  {line || " "}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
