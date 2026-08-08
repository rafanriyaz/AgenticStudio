import React, { useState } from 'react';

// Configurable via VITE_API_URL in .env so this isn't hardcoded to localhost.
const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function App() {
  const [requirement, setRequirement] = useState('');
  const [status, setStatus] = useState('');
  const [fallbackStages, setFallbackStages] = useState([]);
  const [files, setFiles] = useState({});
  const [loading, setLoading] = useState(false);

  const handleRunStudio = async () => {
    setLoading(true);
    setStatus('Initializing AI Agents... (Please wait 30-60 seconds for the Docker Sandbox)');
    setFallbackStages([]);
    setFiles({});

    try {
      const response = await fetch(`${API_URL}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: requirement })
      });

      const data = await response.json();

      if (!response.ok) {
        setStatus(`Error: ${data.detail || 'Request failed.'}`);
        return;
      }

      setStatus(data.status);
      setFallbackStages(data.fallback_stages || []);
      setFiles(data.files || {});
    } catch (error) {
      setStatus('Error: Connection timed out or backend failed.');
    } finally {
      setLoading(false);
    }
  };

  // Function to trigger file downloads directly from memory
  const downloadFile = (filename, content) => {
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  return (
    <div style={{ maxWidth: '900px', margin: '0 auto', padding: '2rem', fontFamily: 'system-ui, sans-serif', color: '#1f2937' }}>

      {/* Header Section */}
      <div style={{ textAlign: 'left', marginBottom: '2.5rem' }}>
        <h1 style={{ margin: '0 0 0.5rem 0', fontSize: '2.5rem' }}>⚙️ Multi-Agent Studio</h1>
        <p style={{ margin: '0', color: '#6b7280', fontSize: '1.1rem' }}>Autonomously convert business requirements into production-ready software.</p>
      </div>

      {/* Input Section */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', marginBottom: '2rem' }}>
        <textarea
          rows="4"
          style={{ width: '100%', padding: '1rem', fontSize: '16px', borderRadius: '8px', border: '1px solid #d1d5db', boxSizing: 'border-box', resize: 'vertical' }}
          value={requirement}
          onChange={(e) => setRequirement(e.target.value)}
          placeholder="Enter your business requirements here..."
        />

        <button
          onClick={handleRunStudio}
          disabled={loading || !requirement.trim()}
          style={{ padding: '14px 28px', cursor: loading ? 'not-allowed' : 'pointer', backgroundColor: loading ? '#9ca3af' : '#2563eb', color: 'white', border: 'none', borderRadius: '8px', fontSize: '16px', fontWeight: 'bold', alignSelf: 'left', transition: 'background-color 0.2s' }}
        >
          {loading ? '⏳ Agents are working...' : '🚀 Run Autonomous Studio'}
        </button>
      </div>

      {/* Status Bar */}
      {status && (
        <div style={{ padding: '1rem', marginBottom: '1rem', borderRadius: '8px', backgroundColor: '#f3f4f6', borderLeft: '4px solid #2563eb', fontSize: '1.1rem' }}>
          <strong>Status: </strong> {status}
        </div>
      )}

      {fallbackStages.length > 0 && (
        <div style={{ padding: '1rem', marginBottom: '2rem', borderRadius: '8px', backgroundColor: '#fffbeb', borderLeft: '4px solid #f59e0b', fontSize: '0.95rem' }}>
          <strong>⚠️ Note:</strong> The Gemini API was rate-limited during this run, so these stages used placeholder output instead of a real model response: {fallbackStages.join(', ')}.
        </div>
      )}

      {/* Generated Files Output */}
      {Object.keys(files).length > 0 && (
        <div>
          <h2 style={{ borderBottom: '2px solid #e5e7eb', paddingBottom: '0.5rem', marginBottom: '1.5rem' }}>📦 Generated Software Package</h2>

          {Object.entries(files).map(([filename, content]) => (
            <div key={filename} style={{ marginBottom: '2rem', border: '1px solid #e5e7eb', borderRadius: '8px', overflow: 'hidden', boxShadow: '0 1px 3px rgba(0,0,0,0.1)' }}>

              <div style={{ backgroundColor: '#f9fafb', padding: '0.75rem 1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'left', borderBottom: '1px solid #e5e7eb' }}>
                <strong style={{ fontFamily: 'monospace', fontSize: '1.1rem', color: '#374151' }}>{filename}</strong>
                <button
                  onClick={() => downloadFile(filename, content)}
                  style={{ padding: '6px 12px', backgroundColor: '#10b981', color: 'white', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold' }}
                >
                  ⬇️ Download
                </button>
              </div>

              <pre style={{ margin: 0, padding: '1.5rem', backgroundColor: '#1e293b', color: '#f8fafc', overflowX: 'auto', fontSize: '14px' }}>
                <code>{content}</code>
              </pre>

            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default App;