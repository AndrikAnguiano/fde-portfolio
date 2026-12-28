import { useEffect, useState } from "react";
import { useFeed } from "./api";
import { ClaimView } from "./ClaimView";
import { QueueView } from "./QueueView";

function PromptView() {
  const { data } = useFeed<{ text: string }>("/api/instructions");
  return (
    <>
      <h1>Agent prompt</h1>
      <p>Everything the agent is told, including the policy terms.</p>
      <pre className="card">{data?.text}</pre>
    </>
  );
}

export function App() {
  const [page, setPage] = useState(window.location.hash.slice(1));

  useEffect(() => {
    const follow = () => {
      setPage(window.location.hash.slice(1));
    };
    window.addEventListener("hashchange", follow);
    return () => {
      window.removeEventListener("hashchange", follow);
    };
  }, []);

  return (
    <>
      <nav>
        <strong>Fernway claims</strong>
        <a href="#">Queue</a>
        <a href="#prompt">Agent prompt</a>
      </nav>
      <main>
        {page === "" && <QueueView />}
        {page === "prompt" && <PromptView />}
        {page.startsWith("C-") && <ClaimView key={page} claimId={page} />}
      </main>
    </>
  );
}
