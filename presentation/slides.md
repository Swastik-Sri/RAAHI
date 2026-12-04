---
marp: true
theme: gaia
_class: lead
paginate: true
backgroundColor: #f8fafc
color: #0f172a
style: |
  section {
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
    padding: 40px 60px;
  }
  h1 {
    color: #065f46;
    font-size: 2.1rem;
    margin-bottom: 0.3rem;
  }
  h2 {
    color: #047857;
    font-size: 1.55rem;
    border-bottom: 2px solid #10b981;
    padding-bottom: 6px;
    margin-top: 0;
    margin-bottom: 0.8rem;
  }
  h3 {
    color: #0f172a;
    font-size: 1.15rem;
    margin-bottom: 0.2rem;
  }
  p, li {
    font-size: 0.92rem;
    line-height: 1.45;
    color: #334155;
  }
  table {
    font-size: 0.82rem;
    width: 100%;
    border-collapse: collapse;
    margin-top: 10px;
  }
  th {
    background-color: #065f46;
    color: #ffffff;
    padding: 8px 12px;
    text-align: left;
  }
  td {
    padding: 7px 12px;
    border-bottom: 1px solid #e2e8f0;
  }
  tr:nth-child(even) {
    background-color: #f1f5f9;
  }
  .highlight-box {
    background: #ecfdf5;
    border-left: 4px solid #059669;
    padding: 10px 14px;
    border-radius: 6px;
    margin: 8px 0;
  }
  .grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
  }
  .grid-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 14px;
  }
  .badge {
    background: #047857;
    color: white;
    font-size: 0.75rem;
    padding: 2px 8px;
    border-radius: 99px;
    font-weight: 700;
  }
  footer {
    font-size: 0.72rem;
    color: #94a3b8;
  }
---

<!-- Slide 1: Title Slide -->
<!-- _class: lead -->
![bg right:38% 85%](https://images.unsplash.com/photo-1544620347-c4fd4a3d5957?auto=format&fit=crop&w=800&q=80)

# RAAHI (राही)
### Safety-First & Comfort-Driven Route Recommendation System

**Pavement Quality Estimation & Dynamic Dijkstra Routing for Urban India**

* **Target Deployment:** Agra Urban Road Network
* **Core Paradigm:** Surface-Aware Routing vs. Pure Shortest-Path
* **Target Users:** Pregnant Passengers, Elderly, Ambulances & Patient Transit

---

<!-- Slide 2: Problem Statement & Motivation -->
## 1. Problem Statement & Motivation

### The Latent Blindspot of Commercial Navigation Engines
* **Shortest $\ne$ Smoother:** Algorithms like Google Maps, Apple Maps, and OSRM optimize almost exclusively for **minimal distance** or **travel duration**.
* **High-Vibration Penalty:** A route that saves 2 minutes often routes through badly rutted, unpaved alleys or high-wear corridors filled with potholes and speedbreakers.
* **Vulnerable Passengers:**
  * **Pregnant Mothers:** Acute vertical accelerations ($>1.5g$) risk placental distress and lumbar shock.
  * **Elderly & Post-Op Patients:** Sudden compression jolts exacerbate spinal disc degeneration and visceral pain.
  * **Vehicle Degradation:** Premature suspension damper blowout, rim cracking, tie-rod shear.

<div class="highlight-box">
  <strong>Key Objective:</strong> Formulate an end-to-end framework combining Deep Learning computer vision and modified graph theory to guide travelers along the <em>physically smoothest</em> corridor without expensive hardware sensor deployment.
</div>

---

<!-- Slide 3: Multi-Source Open Data Pipeline -->
## 2. Multi-Source Open Data Infrastructure

### Zero Cost Data Acquisition — 100% Public Benchmark Integration

| Data Source | Entity Extracted | Role in System Pipeline |
| :--- | :--- | :--- |
| **OpenStreetMap (via OSMnx)** | Agra Road Network Topology | Graph nodes ($V$), directed edges ($E$), lengths ($L$), highway tiers, legal directionality. |
| **RDD2022 (India Subset)** | 26,000+ Annotated Road Images | CRDDC benchmark used to fine-tune YOLOv8 on Indian pavement defects. |
| **Mapillary API v4** | Geotagged Street Imagery | High-resolution street photos tagged to GPS coordinates along Agra roads. |
| **Citizen Reports** | Dynamic Geo-coordinate Reports | Real-time crowdsourced pothole insertion with immediate graph reweighting. |

* **Graph Scale:** 947 nodes, 2,005 directed edges, 702 pre-scored segments.
* **Geographic Coverage:** Full Agra urban municipality bounding box ($[27.14, 77.94] \rightarrow [27.24, 78.07]$).

---

<!-- Slide 4: Computer Vision Defect Detection -->
## 3. Computer Vision: Road Damage Detection

### YOLOv8 Architecture Fine-Tuned on CRDDC RDD2022
The defect detection module categorizes four critical Indian road distress types:

<div class="grid-2">
<div>

* **D00:** Longitudinal Cracks
* **D10:** Transverse Cracks
* **D20:** Alligator (Mesh) Fatigue Cracks
* **D40:** Potholes / Cavities

**Mathematical Composite Badness Score:**
$$\text{Badness}(e) = \min\left(3.5, \sum_{i \in \text{Detections}} w_i \cdot \max(0.35, c_i)\right)$$

where weights $w_{\text{pothole}} = 1.0$, $w_{\text{alligator}} = 0.65$, $w_{\text{crack}} = 0.30$, and $c_i$ is confidence.
</div>
<div>

<div class="highlight-box">
  <strong>Morphological Fallback Engine:</strong><br>
  For lightweight real-time edge execution when neural weights are offline, an OpenCV Black-Hat morphological kernel isolates dark pavement depressions while Canny edge gradients detect crack density in the lower 72% road plane.
</div>

</div>
</div>

---

<!-- Slide 5: Mathematical Routing Formulation -->
## 4. Mathematical Routing Engine: Comfort-Weighted Dijkstra

### Pavement Impedance Formulation
Every directed road edge $e = (u, v, k) \in E$ is assigned a dynamic travel impedance cost:

$$\text{Cost}(e) = \text{Distance}(e) \times \Big(1 + \alpha \cdot \text{Badness}(e)\Big)$$

* **$\alpha = 0$ (Standard Fastest):** Degenerates to classic Euclidean / time shortest path.
* **$\alpha = 1.2$ (Balanced Mode):** Subtly penalizes craters; bypasses severe clusters with $< 5\%$ detour.
* **$\alpha = 3.5$ (Gentle Ride):** Severely penalizes rough segments, routing onto wide arterial avenues (e.g. VIP Road, Fatehabad Corridor).

<div class="grid-3">
  <div class="highlight-box">
    <strong>1. Urban Graph Model</strong><br>
    MultiDiGraph $G(V, E)$ parsed with speed limits and road classes.
  </div>
  <div class="highlight-box">
    <strong>2. Monotonic Priority</strong><br>
    Fibonacci heap Dijkstra runtime: $\mathcal{O}(\|E\| + \|V\|\log\|V\|)$.
  </div>
  <div class="highlight-box">
    <strong>3. Speed Calming Model</strong><br>
    Synthesizes speedbreaker frequency by road classification tier.
  </div>
</div>

---

<!-- Slide 6: System Architecture & Stack -->
## 5. End-to-End System Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                   CLIENT LAYER (React 18 + Leaflet)                    │
│ • Full-Viewport OpenStreetMap (Zero-watermark tiles)                   │
│ • Collapsible Mobile Bottom Sheet  • One-Click "Proof Stats" Dialog    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP REST API (JSON)
┌───────────────────────────────────▼────────────────────────────────────┐
│                    APPLICATION CORE (FastAPI + Uvicorn)                │
│  /api/route           /api/landmarks         /api/damage-markers       │
├───────────────────────────────────┬────────────────────────────────────┤
│   ROUTING ENGINE (NetworkX)       │  VISION ANALYZER (Ultralytics)     │
│   • Modified Dijkstra ($cost_\alpha$) │  • YOLOv8 RDD2022 Inference        │
│   • Multi-tier Speedbreaker Model │  • Black-Hat Morphological CV      │
└───────────────────────────────────┴────────────────────────────────────┘
```

* **Backend:** FastAPI, Python 3.11, Uvicorn, NetworkX, OSMnx.
* **Frontend:** React 18, Vite, Tailwind CSS, Leaflet JS (Mobile-first responsive viewport).
* **Production Deployment:** Containerized with Docker, cloud-ready with `render.yaml`.

---

<!-- Slide 7: Quantitative Proof & Experimental Evaluation -->
## 6. Experimental Evaluation & Proof of Efficacy

### Empirical Validation Across Major Agra Corridors

| Route Corridor | Metric | Fastest Route ($\alpha=0$) | Comfort Route ($\alpha=3.5$) | Absolute Gain |
| :--- | :--- | :---: | :---: | :---: |
| **Agra Cantt $\rightarrow$ Taj Mahal** | Potholes Hit<br>Rough Segments<br>Speed Breakers | 11<br>8<br>62 | **7<br>6<br>48** | **-4 Potholes (-36%)<br>-2 Stretches<br>-14 Bumps** |
| **ISBT $\rightarrow$ SN Hospital** | Potholes Hit<br>Surface Smoothness | 6<br>68/100 | **2<br>92/100** | **-4 Potholes (-67%)<br>+37% Smoother** |
| **Dayalbagh $\rightarrow$ Cantt** | Potholes Hit<br>Comfort Score | 28<br>52/100 | **5<br>91/100** | **-23 Potholes (-82%)<br>+39 pts Comfort** |

<div class="highlight-box">
  <strong>Takeaway Trade-Off:</strong> For an average travel time delta of only <strong>+4 to +6 minutes</strong>, the system eliminates between <strong>35% to 82% of all vehicle vertical shock events</strong>.
</div>

---

<!-- Slide 8: Passenger Health & Vehicle Longevity Impact -->
## 7. Real-World Societal & Physical Impact

### 1. Maternal & Patient Healthcare
* **Spinal Disc Unloading:** Pothole drop impacts generate vertical $g$-force spikes exceeding $1.8g$. Eliminating up to 23 craters prevents micro-concussions in fragile post-operative patients.
* **Obstetric Security:** Smooth transit prevents involuntary abdominal muscle contractions and nausea for pregnant travelers traveling to clinical checkups.

### 2. Vehicle Asset Preservation & Fleet Economics
* **Wheel Rim & Tire Bead Protection:** Severe road cavities cause rim bends, pinch flats, and tire sidewall blistering.
* **Suspension Lifespan:** Eliminates damper bottoming-out, preserving tie-rod ball joints and steering rack alignment.
* **Brake & Transmission Thermal Relief:** Bypassing speed humps reduces cycle braking and clutch wear.

---

<!-- Slide 9: Conclusion & Future Scope -->
## 8. Conclusion & Future Roadmap

### Summary of Achievements
1. Designed and deployed an operational surface-quality routing engine for Agra, India.
2. Formulated a unified cost function joining defect severity with network distance.
3. Delivered an interactive, mobile-optimized live UI featuring real-time verification proof.

### Future Scope
* **Crowdsourced Inertial Telemetry:** Integrate smartphone tri-axial accelerometer data (`z`-axis variance) to continuously auto-calibrate road badness scores.
* **Multi-Modal Transit:** Extend the comfort matrix to auto-rickshaw and e-rickshaw routes.
* **Municipal Dashboard:** Export heatmaps of high-wear clusters directly to local road repair authorities.

<div class="highlight-box" style="text-align: center; margin-top: 25px;">
  <strong>Live System Demo Available Now</strong><br>
  Agra Street Network Topology & Live Pathfinding
</div>
