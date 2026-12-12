import { useRef, useState } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";

function App() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [selectedRep, setSelectedRep] = useState("all");

  const videoRef = useRef(null);

  const handleFile = (selectedFile) => {
    setError("");
    setResult(null);
    setProgress(0);

    if (!selectedFile) return;

    const extension = selectedFile.name.split(".").pop().toLowerCase();

    if (!["mp4", "mov", "avi", "mkv"].includes(extension)) {
      setError("Unsupported format. Please upload MP4, MOV, AVI or MKV.");
      return;
    }

    if (selectedFile.size > 100 * 1024 * 1024) {
      setError("Maximum file size is 100 MB.");
      return;
    }

    setFile(selectedFile);
  };

  const analyzeVideo = async () => {
    if (!file) {
      setError("Please select a video first.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    setProgress(0);

    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();

    xhr.open("POST", `${API_URL}/analyze`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        setProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      setLoading(false);

      if (xhr.status === 200) {
        try {
          const response = JSON.parse(xhr.responseText);
          setResult(response);
        } catch {
          setError("Could not read the analysis response.");
        }
      } else {
        try {
          const response = JSON.parse(xhr.responseText);
          setError(response.detail || "Analysis failed.");
        } catch {
          setError("Analysis failed. Please try another video.");
        }
      }
    };

    xhr.onerror = () => {
      setLoading(false);
      setError("Cannot connect to the analysis server.");
    };

    xhr.ontimeout = () => {
      setLoading(false);
      setError("Analysis timed out. Try a shorter video.");
    };

    xhr.timeout = 180000;
    xhr.send(formData);
  };

  const jumpToTime = (seconds) => {
    if (videoRef.current) {
      videoRef.current.currentTime = seconds;
      videoRef.current.play().catch(() => {});
    }
  };

  const findings = result?.findings || [];

  const visibleFindings =
    selectedRep === "all"
      ? findings
      : findings.filter((finding) => finding.rep === Number(selectedRep));

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <span className="brand-icon">S</span>
          <span>SquatIQ</span>
        </div>

        <span className="header-badge">AI MOVEMENT ANALYSIS</span>
      </header>

      <main className="container">
        <section className="hero">
          <div className="eyebrow">SMARTER STRENGTH TRAINING</div>

          <h1>
            Understand your squat.
            <br />
            <span>Improve with evidence.</span>
          </h1>

          <p>
            Upload a side-view barbell squat video to visualize your movement,
            identify repetitions, and review document-grounded feedback.
          </p>
        </section>

        <section className="upload-card">
          <div className="section-heading">
            <div>
              <h2>Analyze your squat</h2>
              <p>Upload a video to begin your movement assessment.</p>
            </div>
            <span className="step-badge">STEP 01</span>
          </div>

          <label className="upload-zone">
            <div className="upload-icon">↑</div>

            <strong>
              {file ? file.name : "Choose your squat video"}
            </strong>

            <span>
              MP4, MOV, AVI or MKV · Maximum 100 MB · Maximum 60 seconds
            </span>

            <input
              type="file"
              accept=".mp4,.mov,.avi,.mkv"
              onChange={(event) => handleFile(event.target.files[0])}
              disabled={loading}
            />
          </label>

          <div className="recording-tips">
            <strong>Recording tips</strong>
            <span>
              Use a stable side view. Keep your full body, feet and barbell
              visible throughout every repetition.
            </span>
          </div>

          {error && <div className="error">{error}</div>}

          {loading && (
            <div className="progress-section">
              <div className="progress-info">
                <span>
                  {progress < 100
                    ? "Uploading video..."
                    : "Analyzing movement and generating annotations..."}
                </span>
                <span>{progress < 100 ? `${progress}%` : "Processing"}</span>
              </div>

              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{ width: `${progress}%` }}
                />
              </div>

              <p>
                Analysis time depends on video length and processing speed.
              </p>
            </div>
          )}

          <button
            className="primary-button"
            onClick={analyzeVideo}
            disabled={!file || loading}
          >
            {loading ? "Processing..." : "Analyze Video"}
          </button>
        </section>

        {result && (
          <section className="results">
            <div className="results-header">
              <div>
                <div className="eyebrow">ANALYSIS COMPLETE</div>
                <h2>Your movement breakdown</h2>
                <p>
                  Review detected repetitions, estimated measurements and
                  supporting evidence.
                </p>
              </div>

              <span className="success-badge">Processing complete</span>
            </div>

            <div className="stats-grid">
              <div className="stat-card">
                <span>Repetitions</span>
                <strong>{result.repetitions?.length || 0}</strong>
              </div>

              <div className="stat-card">
                <span>Video duration</span>
                <strong>{result.duration_seconds}s</strong>
              </div>

              <div className="stat-card">
                <span>Pose detection</span>
                <strong>{result.pose_detection_rate}%</strong>
              </div>

              <div className="stat-card">
                <span>Assessment findings</span>
                <strong>{findings.length}</strong>
              </div>
            </div>

            <div className="video-card">
              <div className="section-heading">
                <div>
                  <h3>Annotated movement</h3>
                  <p>Body landmarks follow the detected movement.</p>
                </div>
                <span className="step-badge">STEP 02</span>
              </div>

              <video
                ref={videoRef}
                controls
                playsInline
                src={`${API_URL}${result.annotated_video_url}`}
              />

              <p className="video-note">
                Colored markers represent estimated pose landmarks, not
                directly measured anatomical positions.
              </p>
            </div>

            <div className="section-heading rep-heading">
              <div>
                <h3>Repetition analysis</h3>
                <p>Click a repetition to jump to its bottom position.</p>
              </div>
              <span className="step-badge">STEP 03</span>
            </div>

            <div className="rep-grid">
              {result.repetitions?.map((rep) => (
                <button
                  className="rep-card"
                  key={rep.rep}
                  onClick={() => jumpToTime(rep.bottom_time)}
                >
                  <div className="rep-top">
                    <strong>REP {rep.rep}</strong>
                    <span>View evidence ↗</span>
                  </div>

                  <div className="rep-time">
                    Bottom at {rep.bottom_time}s
                  </div>

                  <div className="rep-measurements">
                    <div>
                      <span>Knee angle</span>
                      <strong>
                        {rep.bottom_knee_angle ?? "N/A"}°
                      </strong>
                    </div>

                    <div>
                      <span>Hip angle</span>
                      <strong>
                        {rep.bottom_hip_angle ?? "N/A"}°
                      </strong>
                    </div>

                    <div>
                      <span>Torso angle</span>
                      <strong>
                        {rep.bottom_torso_angle ?? "N/A"}°
                      </strong>
                    </div>
                  </div>

                  <small>Estimated measurements</small>
                </button>
              ))}
            </div>

            {(!result.repetitions || result.repetitions.length === 0) && (
              <div className="empty-state">
                No complete repetitions were detected reliably.
                Try a clearer side-view video.
              </div>
            )}

            <div className="assessment-card">
              <div className="section-heading">
                <div>
                  <h3>Reference-based assessment</h3>
                  <p>
                    Findings are linked to the squat reference document.
                  </p>
                </div>
                <span className="step-badge">STEP 04</span>
              </div>

              <div className="assessment-notice">
                <strong>Evidence-first analysis</strong>
                <p>
                  A detected pose or estimated angle does not automatically
                  prove correct technique. When the required evidence is
                  unavailable, SquatIQ reports "Cannot assess" rather than
                  inventing a pass or fail.
                </p>
              </div>

              <div className="filter-row">
                <label htmlFor="rep-filter">Filter findings</label>

                <select
                  id="rep-filter"
                  value={selectedRep}
                  onChange={(event) => setSelectedRep(event.target.value)}
                >
                  <option value="all">All repetitions</option>

                  {result.repetitions?.map((rep) => (
                    <option key={rep.rep} value={rep.rep}>
                      Rep {rep.rep}
                    </option>
                  ))}
                </select>
              </div>

              <div className="findings-list">
                {visibleFindings.map((finding, index) => (
                  <article
                    className="finding"
                    key={`${finding.rep}-${finding.rule_id}-${index}`}
                  >
                    <div className="finding-top">
                      <div>
                        <span className="finding-rep">
                          REP {finding.rep}
                        </span>

                        <h4>{finding.rule_name}</h4>
                      </div>

                      <span className="uncertain-badge">
                        {finding.result === "cannot_assess"
                          ? "Cannot assess"
                          : finding.result === "meets_standard"
                          ? "Meets standard"
                          : "Does not meet standard"}
                      </span>
                    </div>

                    <p>{finding.explanation}</p>

                    {finding.measurement?.value != null && (
                      <div className="measurement">
                        {finding.measurement.name}:{" "}
                        <strong>
                          {finding.measurement.value}{" "}
                          {finding.measurement.unit}
                        </strong>
                      </div>
                    )}

                    <div className="finding-feedback">
                      <strong>What to do next</strong>
                      <p>{finding.feedback}</p>
                    </div>

                    <div className="finding-footer">
                      <span>
                        Reference pages:{" "}
                        {finding.source_pages?.join(", ")}
                      </span>

                      <button
                        onClick={() => jumpToTime(finding.timestamp)}
                      >
                        View at {finding.timestamp}s ↗
                      </button>
                    </div>

                    {finding.uncertainty && (
                      <small className="uncertainty-text">
                        Limitation: {finding.uncertainty}
                      </small>
                    )}
                  </article>
                ))}
              </div>
            </div>
          </section>
        )}
      </main>

      <footer className="footer">
        <strong>SquatIQ</strong>
        <span>
          AI-assisted movement analysis · Measurements are estimates ·
          Not medical advice
        </span>
      </footer>
    </div>
  );
}

export default App;