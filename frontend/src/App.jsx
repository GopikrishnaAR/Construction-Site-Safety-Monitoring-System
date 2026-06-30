import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Shield, 
  Video, 
  FileText, 
  Settings, 
  Upload, 
  Activity, 
  AlertTriangle, 
  Users,
  CheckCircle,
  Download,
  Trash2,
  Plus,
  RefreshCw
} from 'lucide-react';

const API_URL = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
  ? 'http://localhost:8000'
  : 'https://construction-site-safety-monitoring.onrender.com';

function App() {
  const [activeTab, setActiveTab] = useState('monitor');
  const [status, setStatus] = useState(null);
  const [events, setEvents] = useState([]);
  const [selectedCam, setSelectedCam] = useState('');
  const [cameraList, setCameraList] = useState([]);
  
  // Settings Form States
  const [newCamId, setNewCamId] = useState('');
  const [newCamName, setNewCamName] = useState('');
  const [newCamSource, setNewCamSource] = useState('');
  const [newCamType, setNewCamType] = useState('video');
  const [polyCoords, setPolyCoords] = useState('[[100,200],[540,200],[600,450],[50,450]]');
  const [barrierLine, setBarrierLine] = useState('{"start":[150,180],"end":[480,180]}');
  
  // Alert settings
  const [enableSound, setEnableSound] = useState(true);
  const [enableEmail, setEnableEmail] = useState(false);
  const [enableSlack, setEnableSlack] = useState(false);
  const [emailRecipient, setEmailRecipient] = useState('');
  const [slackWebhook, setSlackWebhook] = useState('');

  // Logs filters
  const [filterCam, setFilterCam] = useState('All');
  const [filterViol, setFilterViol] = useState('All');
  const [filterSev, setFilterSev] = useState('All');

  // Video Upload
  const [uploadFile, setUploadFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState('');

  // Auto-refresh data
  useEffect(() => {
    fetchStatus();
    fetchEvents();
    
    const interval = setInterval(() => {
      fetchStatus();
      fetchEvents();
    }, 2000);
    
    return () => clearInterval(interval);
  }, [filterCam, filterViol, filterSev]);

  const fetchStatus = async () => {
    try {
      const res = await axios.get(`${API_URL}/api/status`);
      setStatus(res.data);
      setCameraList(res.data.cameras || []);
      if (!selectedCam && res.data.cameras && res.data.cameras.length > 0) {
        setSelectedCam(res.data.cameras[0].id);
      }
    } catch (err) {
      console.error('Error fetching status:', err);
      setStatus(null);
    }
  };

  const fetchEvents = async () => {
    try {
      const params = {};
      if (filterCam !== 'All') params.camera_id = filterCam;
      if (filterViol !== 'All') params.violation_type = filterViol;
      if (filterSev !== 'All') params.severity = filterSev;
      
      const res = await axios.get(`${API_URL}/api/events`, { params });
      setEvents(res.data || []);
    } catch (err) {
      console.error('Error fetching events:', err);
    }
  };

  const handleAddCamera = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        id: newCamId,
        name: newCamName,
        source: newCamSource,
        type: newCamType,
        zone_polygon: JSON.parse(polyCoords),
        barrier_line: JSON.parse(barrierLine)
      };
      const res = await axios.post(`${API_URL}/api/cameras`, payload);
      if (res.data.status === 'success') {
        alert('Camera stream added successfully!');
        setNewCamId('');
        setNewCamName('');
        setNewCamSource('');
        fetchStatus();
      } else {
        alert('Error: ' + res.data.message);
      }
    } catch (err) {
      alert('Failed to parse coordinates or API request failed.');
    }
  };

  const handleDeleteCamera = async (camId) => {
    if (!window.confirm(`Are you sure you want to remove camera: ${camId}?`)) return;
    try {
      const res = await axios.delete(`${API_URL}/api/cameras/${camId}`);
      if (res.data.status === 'success') {
        alert('Camera stream terminated.');
        fetchStatus();
        if (selectedCam === camId) setSelectedCam('');
      } else {
        alert('Error: ' + res.data.message);
      }
    } catch (err) {
      alert('Delete camera API call failed.');
    }
  };

  const handleSaveAlerts = async () => {
    try {
      const payload = {
        enable_sound: enableSound,
        enable_email: enableEmail,
        enable_slack: enableSlack,
        email_recipient: emailRecipient,
        slack_webhook_url: slackWebhook
      };
      await axios.post(`${API_URL}/api/set-alerts`, payload);
      alert('Notification settings saved successfully!');
    } catch (err) {
      alert('Failed to save alert settings.');
    }
  };

  const handleVideoUpload = async (e) => {
    e.preventDefault();
    if (!uploadFile) return;
    
    setUploading(true);
    setUploadProgress('Uploading video file to backend server...');
    const formData = new FormData();
    formData.append('file', uploadFile);
    
    try {
      const res = await axios.post(`${API_URL}/api/upload-video`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      
      if (res.data.status === 'success') {
        setUploadProgress('Initializing safety analysis stream thread...');
        const camId = `upload_${Date.now()}`;
        const camName = `Uploaded: ${uploadFile.name}`;
        
        const payload = {
          id: camId,
          name: camName,
          source: res.data.file_path,
          type: 'video',
          zone_polygon: [[100, 200], [540, 200], [600, 450], [50, 450]],
          barrier_line: { start: [150, 180], end: [480, 180] }
        };
        
        await axios.post(`${API_URL}/api/cameras`, payload);
        setSelectedCam(camId);
        setActiveTab('monitor');
        alert('Video uploaded and safety stream initialized successfully!');
        setUploadFile(null);
      } else {
        alert('Upload failed: ' + res.data.message);
      }
    } catch (err) {
      console.error(err);
      alert('API Video upload error occurred.');
    } finally {
      setUploading(false);
      setUploadProgress('');
    }
  };

  // UI calculations
  const systemStatus = status ? 'OPERATIONAL' : 'OFFLINE';
  const compliance = status ? status.daily_stats.compliance_rate : 100.0;
  const violationsCount = status ? status.daily_stats.total_violations : 0;
  const workersCount = status ? status.daily_stats.total_workers : 0;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header Bar */}
      <header className="app-header">
        <div className="brand-section">
          <div className="logo-wrapper">
            <Shield className="w-6 h-6" />
          </div>
          <div>
            <h1 className="brand-title">🚧 AI Construction Safety Monitoring</h1>
            <p className="brand-subtitle">Real-time PPE Detection, Geofencing Intrusion & Worker Behavior Analytics</p>
          </div>
        </div>
        
        <div>
          <div className="status-badge">
            <span className={`status-indicator ${systemStatus === 'OPERATIONAL' ? 'operational' : 'offline'}`} />
            <span>ENGINE: {systemStatus}</span>
          </div>
        </div>
      </header>

      {/* Main Layout Container */}
      <main className="app-container">
        {/* KPI Row */}
        <section className="kpi-row">
          <div className="kpi-card">
            <div>
              <p className="kpi-label">👷 Active Workers</p>
              <h3 className="kpi-value">{workersCount}</h3>
              <p className="brand-subtitle">Across all live feeds</p>
            </div>
            <div className="kpi-icon-wrapper sky">
              <Users className="w-7 h-7" />
            </div>
          </div>

          <div className="kpi-card">
            <div>
              <p className="kpi-label">🛡️ Compliance Rating</p>
              <h3 className="kpi-value" style={{ color: 'var(--success)' }}>{compliance.toFixed(1)}%</h3>
              <p className="brand-subtitle">Today's aggregate safety rating</p>
            </div>
            <div className="kpi-icon-wrapper emerald">
              <CheckCircle className="w-7 h-7" />
            </div>
          </div>

          <div className="kpi-card">
            <div>
              <p className="kpi-label">🚨 Total Violations</p>
              <h3 className="kpi-value" style={{ color: 'var(--danger)' }}>{violationsCount}</h3>
              <p className="brand-subtitle">Safety infractions logged today</p>
            </div>
            <div className={`kpi-icon-wrapper rose ${violationsCount > 0 ? 'pulse' : ''}`}>
              <AlertTriangle className="w-7 h-7" />
            </div>
          </div>
        </section>

        {/* Navigation Tabs */}
        <div className="tabs-navigation">
          <button 
            onClick={() => setActiveTab('monitor')}
            className={`tab-button ${activeTab === 'monitor' ? 'active' : ''}`}
          >
            <Video className="w-4 h-4" /> Live Feed Monitor
          </button>
          <button 
            onClick={() => setActiveTab('logs')}
            className={`tab-button ${activeTab === 'logs' ? 'active' : ''}`}
          >
            <FileText className="w-4 h-4" /> Incident Logs
          </button>
          <button 
            onClick={() => setActiveTab('settings')}
            className={`tab-button ${activeTab === 'settings' ? 'active' : ''}`}
          >
            <Settings className="w-4 h-4" /> Geofencing & Settings
          </button>
          <button 
            onClick={() => setActiveTab('upload')}
            className={`tab-button ${activeTab === 'upload' ? 'active' : ''}`}
          >
            <Upload className="w-4 h-4" /> Upload CCTV Visuals
          </button>
        </div>

        {/* Tab Body Contents */}
        <section style={{ flexGrow: 1 }}>
          {activeTab === 'monitor' && (
            <div className="dashboard-layout">
              {/* Left Column: Visual feed */}
              <div className="panel-card" style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                <div className="panel-header" style={{ borderBottom: 'none', paddingBottom: 0, marginBottom: 0 }}>
                  <h4 className="panel-title">
                    <Video className="w-5 h-5 text-sky-400" /> CCTV Stream Canvas
                  </h4>
                  
                  <select 
                    value={selectedCam}
                    onChange={(e) => setSelectedCam(e.target.value)}
                    className="stream-selector"
                  >
                    {cameraList.map(c => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                    {cameraList.length === 0 && <option value="">No streams connected</option>}
                  </select>
                </div>

                <div className="video-canvas-container">
                  {systemStatus === 'OPERATIONAL' && selectedCam ? (
                    <img 
                      src={`${API_URL}/api/live-frame/${selectedCam}?t=${Date.now()}`}
                      alt="Live CCTV Feed"
                      className="video-element"
                      onError={(e) => {
                        e.target.src = 'https://images.unsplash.com/photo-1590073844006-33379778ae09?q=80&w=640&auto=format&fit=crop';
                      }}
                    />
                  ) : (
                    <div className="stream-offline-message">
                      <AlertTriangle className="w-12 h-12 text-slate-500 mx-auto" />
                      <h5>Stream Source Offline</h5>
                      <p>FastAPI backend is offline or camera feed is disconnected. Check Geofencing & Settings tab to review configs.</p>
                    </div>
                  )}
                </div>
              </div>

              {/* Right Column: Real-time warnings */}
              <div className="panel-card" style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', height: '100%' }}>
                <h4 className="panel-title" style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '1rem' }}>
                  <AlertTriangle className="w-5 h-5 text-rose-500" /> Live Safety Warning Feed
                </h4>

                <div className="alerts-list-container">
                  {events.slice(0, 10).map((evt) => (
                    <div key={evt.id} className="alert-item-card">
                      <div className="alert-item-header">
                        <span className="alert-item-title">🚨 {evt.violation_type}</span>
                        <span className="alert-item-time">{new Date(evt.timestamp).toLocaleTimeString()}</span>
                      </div>
                      <div className="alert-item-body">
                        <span>Worker ID: <strong>#{evt.worker_id}</strong></span>
                        <span>Camera: <strong>{evt.camera_id}</strong></span>
                      </div>
                    </div>
                  ))}
                  
                  {events.length === 0 && (
                    <div style={{ textAlign: 'center', padding: '4rem 1rem', color: 'var(--text-light)' }}>
                      <CheckCircle className="w-10 h-10 text-slate-300 mx-auto mb-2" />
                      <p style={{ fontSize: '0.8rem', fontWeight: 600 }}>No safety violations detected.</p>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {activeTab === 'logs' && (
            <div className="panel-card" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
              <div className="panel-header">
                <div>
                  <h3 style={{ fontSize: '1.1rem', fontWeight: 800 }}>Site Safety Violation Ledger</h3>
                  <p className="brand-subtitle">Review historical log entries and snapshot coordinates</p>
                </div>
                
                <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
                  <select 
                    value={filterCam} 
                    onChange={(e) => setFilterCam(e.target.value)}
                    className="stream-selector"
                  >
                    <option value="All">All Cameras</option>
                    {cameraList.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>

                  <select 
                    value={filterViol} 
                    onChange={(e) => setFilterViol(e.target.value)}
                    className="stream-selector"
                  >
                    <option value="All">All Violations</option>
                    <option value="Helmet Missing">Helmet Missing</option>
                    <option value="Vest Missing">Vest Missing</option>
                    <option value="Restricted Zone Entry">Restricted Zone Entry</option>
                    <option value="Running">Running</option>
                    <option value="Falling">Falling</option>
                  </select>

                  <button 
                    onClick={() => window.open(`${API_URL}/api/report`, '_blank')}
                    className="btn btn-primary"
                  >
                    <Download className="w-4 h-4" /> Download PDF Report
                  </button>
                </div>
              </div>

              {/* Table */}
              <div style={{ overflowX: 'auto' }}>
                <table className="logs-table">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Worker ID</th>
                      <th>Infraction Type</th>
                      <th>Camera Source</th>
                      <th>Severity</th>
                      <th>Confidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {events.map((evt) => (
                      <tr key={evt.id}>
                        <td>{new Date(evt.timestamp).toLocaleString()}</td>
                        <td style={{ fontWeight: 700 }}>Worker #{evt.worker_id}</td>
                        <td>
                          <span className={`badge-viol ${
                            evt.violation_type === 'Restricted Zone Entry' || evt.violation_type === 'Falling' 
                              ? 'red' 
                              : 'orange'
                          }`}>
                            {evt.violation_type}
                          </span>
                        </td>
                        <td>{evt.camera_id}</td>
                        <td style={{ fontWeight: 800, fontSize: '0.65rem', color: 'var(--danger)' }}>{evt.severity.toUpperCase()}</td>
                        <td>{(evt.confidence * 100).toFixed(0)}%</td>
                      </tr>
                    ))}
                    {events.length === 0 && (
                      <tr>
                        <td colSpan="6" style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-light)', fontWeight: 600 }}>
                          No violation log entries recorded.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'settings' && (
            <div className="dashboard-layout">
              {/* Left Box: Register Stream */}
              <div className="panel-card">
                <h3 className="panel-title" style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '1rem', marginBottom: '1.5rem' }}>
                  <Plus className="w-5 h-5 text-sky-500" /> Register Camera Stream
                </h3>
                
                <form onSubmit={handleAddCamera} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                  <div className="form-grid">
                    <div className="form-group">
                      <label>Camera ID (Unique)</label>
                      <input 
                        type="text" 
                        required
                        placeholder="e.g. gate_cam" 
                        value={newCamId}
                        onChange={(e) => setNewCamId(e.target.value)}
                        className="form-input" 
                      />
                    </div>
                    <div className="form-group">
                      <label>Friendly Camera Name</label>
                      <input 
                        type="text" 
                        required
                        placeholder="e.g. Gate Cam Entrance" 
                        value={newCamName}
                        onChange={(e) => setNewCamName(e.target.value)}
                        className="form-input" 
                      />
                    </div>
                  </div>

                  <div className="form-grid">
                    <div className="form-group">
                      <label>Stream Source (RTSP URL / Webcam Index)</label>
                      <input 
                        type="text" 
                        required
                        placeholder="rtsp://... or 0" 
                        value={newCamSource}
                        onChange={(e) => setNewCamSource(e.target.value)}
                        className="form-input" 
                      />
                    </div>
                    <div className="form-group">
                      <label>Source Type</label>
                      <select 
                        value={newCamType}
                        onChange={(e) => setNewCamType(e.target.value)}
                        className="form-input"
                      >
                        <option value="video">Recorded Video File</option>
                        <option value="rtsp">CCTV (RTSP Feed)</option>
                        <option value="webcam">Webcam Interface</option>
                      </select>
                    </div>
                  </div>

                  <div className="form-group">
                    <label>Geofence Polygon Area Coordinates (JSON Array)</label>
                    <textarea 
                      rows="2"
                      value={polyCoords}
                      onChange={(e) => setPolyCoords(e.target.value)}
                      className="form-textarea"
                    />
                  </div>

                  <div className="form-group">
                    <label>Barrier Hazard Line Coordinates (JSON)</label>
                    <input 
                      type="text" 
                      value={barrierLine}
                      onChange={(e) => setBarrierLine(e.target.value)}
                      className="form-input" 
                    />
                  </div>

                  <button type="submit" className="btn btn-primary btn-full" style={{ padding: '0.8rem' }}>
                    🚀 Register & Start Camera Stream
                  </button>
                </form>
              </div>

              {/* Right Box: Alert Config & Connected Cameras */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                <div className="panel-card">
                  <h3 className="panel-title" style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '1rem', marginBottom: '1.25rem' }}>
                    <Settings className="w-5 h-5 text-sky-500" /> Notification Alert Settings
                  </h3>
                  
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                    <div className="checkbox-grid">
                      <label className="checkbox-label-card">
                        <input 
                          type="checkbox" 
                          checked={enableSound}
                          onChange={(e) => setEnableSound(e.target.checked)}
                        />
                        <span>Audio Alarm</span>
                      </label>
                      
                      <label className="checkbox-label-card">
                        <input 
                          type="checkbox" 
                          checked={enableEmail}
                          onChange={(e) => setEnableEmail(e.target.checked)}
                        />
                        <span>Email SMTP</span>
                      </label>

                      <label className="checkbox-label-card">
                        <input 
                          type="checkbox" 
                          checked={enableSlack}
                          onChange={(e) => setEnableSlack(e.target.checked)}
                        />
                        <span>Slack Alerts</span>
                      </label>
                    </div>

                    <div className="form-group">
                      <label>Safety Officer Email Address</label>
                      <input 
                        type="email" 
                        placeholder="safety@site.com"
                        value={emailRecipient}
                        onChange={(e) => setEmailRecipient(e.target.value)}
                        className="form-input" 
                      />
                    </div>

                    <div className="form-group">
                      <label>Slack Webhook URL String</label>
                      <input 
                        type="text" 
                        placeholder="https://hooks.slack.com/services/..."
                        value={slackWebhook}
                        onChange={(e) => setSlackWebhook(e.target.value)}
                        className="form-input" 
                      />
                    </div>

                    <button onClick={handleSaveAlerts} className="btn btn-primary btn-full">
                      💾 Save Notification Settings
                    </button>
                  </div>
                </div>

                {/* Connected Streams Management List */}
                <div className="panel-card">
                  <h3 className="panel-title" style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '1rem', marginBottom: '1rem' }}>
                    <Video className="w-5 h-5 text-sky-500" /> Active Connected Camera Feeds
                  </h3>
                  
                  <div style={{ maxHeight: '180px', overflowY: 'auto' }}>
                    {cameraList.map(c => (
                      <div key={c.id} className="camera-row-item">
                        <div>
                          <p className="camera-row-title">{c.name}</p>
                          <p className="camera-row-subtitle">ID: {c.id} | Source: {c.source}</p>
                        </div>
                        <button 
                          onClick={() => handleDeleteCamera(c.id)}
                          className="delete-btn"
                          title="Remove Stream"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                    {cameraList.length === 0 && (
                      <p style={{ textAlign: 'center', fontSize: '0.8rem', color: 'var(--text-light)', padding: '1rem' }}>
                        No active cameras connected.
                      </p>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'upload' && (
            <div className="panel-card" style={{ maxWidth: '560px', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div>
                <h3 style={{ fontSize: '1.1rem', fontWeight: 800 }}>🎥 Upload Recorded CCTV Footage</h3>
                <p className="brand-subtitle">Upload a video clip of your job site to dynamically initiate safety check streams.</p>
              </div>

              <form onSubmit={handleVideoUpload} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                <div className="dropzone-container">
                  <input 
                    type="file" 
                    accept="video/*" 
                    onChange={(e) => setUploadFile(e.target.files[0])}
                    className="dropzone-input"
                  />
                  <Upload className="w-10 h-10 text-slate-400" />
                  <span className="dropzone-text">
                    {uploadFile ? `Selected: ${uploadFile.name}` : 'Drag & drop a video file here, or click to browse'}
                  </span>
                  <span className="dropzone-subtext">Accepts MP4, AVI, or MOV formats up to 200MB</span>
                </div>

                {uploading && (
                  <div className="upload-alert-box">
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>{uploadProgress}</span>
                  </div>
                )}

                <button 
                  type="submit" 
                  disabled={!uploadFile || uploading}
                  className={`btn btn-primary btn-full ${!uploadFile || uploading ? 'disabled' : ''}`}
                  style={{ opacity: !uploadFile || uploading ? 0.6 : 1, cursor: !uploadFile || uploading ? 'not-allowed' : 'pointer' }}
                >
                  🚀 Upload Visuals & Start Analysis
                </button>
              </form>
            </div>
          )}
        </section>
      </main>

      <footer className="footer">
        &copy; {new Date().getFullYear()} Construction Site Safety AI Monitoring. Production Ready.
      </footer>
    </div>
  );
}

export default App;
