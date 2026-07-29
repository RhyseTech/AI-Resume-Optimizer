import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const mockJob = { status: "done", result: { parse_confidence: 0.94, skills: ["Python", "PostgreSQL", "AWS"] } };

function App() {
  const [job, setJob] = useState({ status: "queued" });
  const [evidence, setEvidence] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setJob(mockJob), 800);
    return () => clearTimeout(timer);
  }, []);

  return <main>
    <header><span className="eyebrow">AI Resume Optimizer</span><h1>Make your resume clearer, not less truthful.</h1><p>Upload, analyze, and review every evidence-backed change.</p></header>
    <section className="upload"><h2>Start an analysis</h2><button onClick={() => setJob({ status: "queued" })}>Upload resume</button><span className="job">Job status: {job.status}</span></section>
    {job.status === "done" && <section className="dashboard"><div><span className="label">Parse confidence</span><strong>94%</strong></div><div><span className="label">Detected skills</span><strong>{job.result.skills.length}</strong></div><button className="evidence" onClick={() => setEvidence(!evidence)}>{evidence ? "Hide evidence" : "Show evidence"}</button>{evidence && <p className="evidenceText">Evidence spans are linked to the original parsed resume and will appear beside each suggestion.</p>}</section>}
  </main>;
}

createRoot(document.getElementById("root")).render(<App />);
