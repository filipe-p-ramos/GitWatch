import React from "react";
import { ArrowDownCircle, ArrowUpCircle, Cloud } from "lucide-react";
import { formatRelativeTime } from "../lib/api.js";

export default function TimelineGraph({
  commits,
  repos,
  selectedRepoId,
  onSelectRepo,
}) {
  const filtered =
    selectedRepoId === "all"
      ? commits
      : commits.filter((c) => c.repo_id === selectedRepoId);

  return (
    <section className="graph-section">
      <div className="section-header">
        <span>Timeline em Tempo Real</span>
        <div className="section-header-right">
          <select
            className="filter-select"
            value={selectedRepoId}
            onChange={(e) => onSelectRepo(e.target.value)}
          >
            <option value="all">Todos ({repos.length})</option>
            {repos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="graph-scroll">
        {filtered.length === 0 ? (
          <div className="empty-state">
            <p>Nenhum commit encontrado ainda. Adicione uma pasta com projetos Git.</p>
          </div>
        ) : (
          filtered.map((commit, idx) => {
            const isHead = commit.refs && commit.refs.some((r) => r.includes("HEAD"));
            const isIncoming = commit.state === "incoming";
            const isOutgoing = commit.state === "outgoing";
            const branchRef =
              commit.refs?.find((r) => r.startsWith("HEAD -> "))?.replace("HEAD -> ", "") ||
              commit.refs?.find((r) => r.includes("origin/")) ||
              null;

            return (
              <div
                key={`${commit.repo_id}-${commit.hash}-${idx}`}
                className={`commit-graph-row ${isIncoming ? "incoming" : ""}`}
                title={`${commit.repo_name} · ${commit.short_hash}\n${commit.author}\n${commit.subject}`}
              >
                <div className="graph-rail">
                  <span
                    className={`graph-node ${isIncoming ? "incoming" : ""}`}
                    style={{
                      background: isIncoming
                        ? "#38bdf8"
                        : isOutgoing
                        ? "#c084fc"
                        : commit.repo_color,
                    }}
                  />
                </div>

                <div className="commit-info">
                  {selectedRepoId === "all" && (
                    <span
                      className="commit-repo-tag"
                      style={{ background: commit.repo_color }}
                    >
                      {commit.repo_name}
                    </span>
                  )}
                  <span className={`commit-subject ${isHead || isIncoming ? "head" : ""}`}>
                    {commit.subject}
                  </span>
                  {branchRef && (
                    <span className="commit-ref-pill">{branchRef.replace("origin/", "")}</span>
                  )}
                  <span className="commit-state-icon">
                    {isIncoming ? (
                      <ArrowDownCircle
                        size={12}
                        color="#38bdf8"
                        title="Novo no GitHub — aguardando Pull"
                      />
                    ) : isOutgoing ? (
                      <ArrowUpCircle
                        size={12}
                        color="#c084fc"
                        title="Local — aguardando Push"
                      />
                    ) : (
                      <Cloud size={11} color="#71717a" title="Sincronizado" />
                    )}
                  </span>
                  <span className="commit-time">{formatRelativeTime(commit.date)}</span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
