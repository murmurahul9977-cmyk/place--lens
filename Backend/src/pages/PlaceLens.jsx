import React, { useState, useEffect } from "react";
import axios from "axios";

export default function PlaceLens() {
  const [image, setImage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);

  const API_URL = process.env.REACT_APP_BACKEND_URL || "http://localhost:8001";

  useEffect(() => {
    fetchHistory();
  }, []);

  const fetchHistory = async () => {
    try {
      const res = await axios.get(`${API_URL}/api/history`);
      setHistory(res.data);
    } catch (err) {
      console.error("History load failed", err);
    }
  };

  const handleImageChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => setImage(reader.result);
      reader.readAsDataURL(file);
    }
  };

  const handleIdentify = async () => {
    if (!image) return;
    setLoading(true);
    setResult(null);
    try {
      const res = await axios.post(`${API_URL}/api/identify`, {
        image_base64: image,
      });
      setResult(res.data);
      fetchHistory();
    } catch (err) {
      alert("Error identifying image");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: "20px", maxWidth: "600px", margin: "0 auto" }}>
      <header style={{ textAlign: "center", marginBottom: "30px" }}>
        <h1 style={{ fontSize: "2rem", color: "#10B981" }}>Place Lens</h1>
        <p style={{ color: "#aaa" }}>Upload a photo to identify the location</p>
      </header>

      <main style={{ background: "#1A2235", padding: "20px", borderRadius: "12px" }}>
        <input type="file" accept="image/*" onChange={handleImageChange} style={{ marginBottom: "15px", display: "block" }} />
        
        {image && (
          <img src={image} alt="Preview" style={{ width: "100%", maxHeight: "300px", objectFit: "cover", borderRadius: "8px", marginBottom: "15px" }} />
        )}

        <button 
          onClick={handleIdentify} 
          disabled={loading || !image}
          style={{ width: "100%", padding: "12px", background: "#10B981", border: "none", color: "#fff", borderRadius: "8px", cursor: "pointer", fontWeight: "bold" }}
        >
          {loading ? "Identifying..." : "Identify Place"}
        </button>

        {result && (
          <div style={{ marginTop: "20px", borderTop: "1px solid #333", paddingTop: "15px" }}>
            <h2 style={{ color: "#F59E0B" }}>Result:</h2>
            <p><strong>Place:</strong> {result.place_name || "Unknown"}</p>
            <p><strong>Country:</strong> {result.country || "Unknown"}</p>
            <p><strong>Description:</strong> {result.description || "N/A"}</p>
          </div>
        )}
      </main>
    </div>
  );
}
  