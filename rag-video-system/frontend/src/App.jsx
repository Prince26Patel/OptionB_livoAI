import { useState } from 'react'
import './App.css'

export default function App() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [sources, setSources] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [topK, setTopK] = useState(5)
  const [showIngestionModal, setShowIngestionModal] = useState(false)
  const [youtubeUrl, setYoutubeUrl] = useState('')
  const [ingestLoading, setIngestLoading] = useState(false)
  const [ingestError, setIngestError] = useState('')

  // Extract YouTube video ID from URL
  function extractYoutubeId(url) {
    const patterns = [
      /(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/,
      /youtube\.com\/embed\/([a-zA-Z0-9_-]{11})/,
    ]
    
    for (let pattern of patterns) {
      const match = url.match(pattern)
      if (match) return match[1]
    }
    return null
  }

  async function handleIngestion(e) {
    e.preventDefault()
    
    if (!youtubeUrl.trim()) {
      setIngestError('Please enter a YouTube URL')
      return
    }

    const videoId = extractYoutubeId(youtubeUrl)
    if (!videoId) {
      setIngestError('Invalid YouTube URL. Please check and try again.')
      return
    }

    setIngestLoading(true)
    setIngestError('')
    setSuccess('')

    try {
      const response = await fetch('http://localhost:8000/ingest', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          video_id: videoId,
          video_name: 'Auto-extracted Video'  // Will be updated by backend
        })
      })

      if (!response.ok) {
        throw new Error(`Ingestion failed: ${response.status}`)
      }

      const data = await response.json()
      setSuccess(`✓ Ingested ${data.chunks_inserted} chunks from the video!`)
      setYoutubeUrl('')
      setTimeout(() => {
        setShowIngestionModal(false)
        setSuccess('')
      }, 2000)
    } catch (err) {
      setIngestError(`Error: ${err.message}`)
      console.error('Ingestion error:', err)
    } finally {
      setIngestLoading(false)
    }
  }

  async function askQuestion(e) {
    e.preventDefault()
    
    if (!question.trim()) {
      setError('Please enter a question')
      return
    }

    setLoading(true)
    setError('')
    setAnswer('')
    setSources([])

    try {
      const response = await fetch('http://localhost:8000/query', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ 
          question: question.trim(),
          top_k: topK
        })
      })

      if (!response.ok) {
        throw new Error(`API Error: ${response.status}`)
      }

      const data = await response.json()
      setAnswer(data.answer)
      setSources(data.sources || [])
    } catch (err) {
      setError(`Error: ${err.message}. Make sure the FastAPI server is running.`)
      console.error('Query error:', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-container">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-header">
          <h2>RAG System</h2>
        </div>
        
        <button 
          className="new-chat-btn"
          onClick={() => {
            setQuestion('')
            setAnswer('')
            setSources([])
            setError('')
          }}
        >
          + New Chat
        </button>

        <button 
          className="ingestion-btn"
          onClick={() => setShowIngestionModal(true)}
        >
          ⬇️ Ingest Video
        </button>

        <div className="sidebar-footer">
          <p>Add YouTube videos to your knowledge base</p>
        </div>
      </aside>

      {/* Main Content */}
      <div className="main-container">
        <div className="chat-area">
          {!answer ? (
            <div className="empty-state">
              <div className="empty-state-content">
                <h1>Welcome to RAG Video Q&A</h1>
                <p>Ask questions about your ingested videos</p>
              </div>
            </div>
          ) : (
            <div className="messages">
              <div className="message user-message">
                <div className="message-content">
                  {question}
                </div>
              </div>

              <div className="message assistant-message">
                <div className="message-content">
                  {answer}
                </div>
                
                {sources.length > 0 && (
                  <div className="sources-container">
                    <div className="sources-header">📌 Sources</div>
                    {sources.map((source, idx) => (
                      <div key={idx} className="source-item-compact">
                        <div className="source-title">{source.source}</div>
                        <div className="source-meta">
                          {source.start_time && `@ ${source.start_time.toFixed(1)}s`}
                          {source.similarity && ` • ${(source.similarity * 100).toFixed(0)}% match`}
                        </div>
                        <div className="source-preview">{source.text?.substring(0, 150)}...</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="input-area">
          {error && <div className="error-message">{error}</div>}
          
          <form onSubmit={askQuestion} className="input-form">
            <div className="input-wrapper">
              <textarea
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a question about the videos..."
                rows="1"
                disabled={loading}
                className="input-textarea"
              />
              <button 
                type="submit" 
                disabled={loading || !question.trim()}
                className="send-btn"
              >
                {loading ? '⏳' : '↑'}
              </button>
            </div>
            
            <div className="input-footer">
              <label>Results: 
                <select 
                  value={topK} 
                  onChange={(e) => setTopK(parseInt(e.target.value))}
                  disabled={loading}
                  className="topk-select"
                >
                  <option value="3">3</option>
                  <option value="5">5</option>
                  <option value="10">10</option>
                </select>
              </label>
              <p className="footer-text">RAG Video System • Powered by gpt2 + Sentence-Transformers</p>
            </div>
          </form>
        </div>
      </div>

      {/* Ingestion Modal */}
      {showIngestionModal && (
        <div className="modal-overlay" onClick={() => !ingestLoading && setShowIngestionModal(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Ingest YouTube Video</h2>
              <button 
                className="modal-close" 
                onClick={() => setShowIngestionModal(false)}
                disabled={ingestLoading}
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleIngestion} className="modal-content">
              <div className="form-group">
                <label htmlFor="youtube-url">YouTube URL</label>
                <input
                  id="youtube-url"
                  type="text"
                  value={youtubeUrl}
                  onChange={(e) => setYoutubeUrl(e.target.value)}
                  placeholder="https://youtube.com/watch?v=... or https://youtu.be/..."
                  disabled={ingestLoading}
                  className="form-input"
                />
              </div>

              {ingestError && (
                <div className="error-message modal-error">
                  {ingestError}
                </div>
              )}

              {success && (
                <div className="success-message modal-success">
                  {success}
                </div>
              )}

              <div className="modal-actions">
                <button 
                  type="button" 
                  className="btn-secondary"
                  onClick={() => setShowIngestionModal(false)}
                  disabled={ingestLoading}
                >
                  Cancel
                </button>
                <button 
                  type="submit" 
                  className="btn-primary"
                  disabled={ingestLoading || !youtubeUrl.trim()}
                >
                  {ingestLoading ? 'Processing...' : 'Ingest Video'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
