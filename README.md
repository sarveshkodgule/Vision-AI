# Vision-AI — Myopia Screening & Clinical Decision Support System

Vision-AI is a full-stack healthcare web application for early myopia risk screening, clinical progression tracking, and AI-assisted retinal fundus analysis. It connects patients and ophthalmologists through separate role-based portals, combining tabular Machine Learning (XGBoost) with Computer Vision (EfficientNet-B0 + Grad-CAM++).

---

## Live Deployment

- **Frontend (Vercel):** https://vision-ai-rho-six.vercel.app
- **Backend API (Render):** https://vision-ai-backend-3nrb.onrender.com
- **ML / Computer Vision Service (Render):** https://vision-ai-5wxk.onrender.com

---

## Key Features

### Patient Portal
- **Lifestyle Myopia Screening:** Predicts myopia risk (`Low`, `Moderate`, `High`) from age, gender, screen time, reading hours, work hours, sleep, outdoor activity, and parental myopia history using **XGBoost**.
- **What-If Lifestyle Simulator:** Lets patients see how reducing screen time or increasing outdoor activity affects their risk score without altering saved records.
- **Bilingual Support:** Full **English** and **Marathi** interface.
- **Reports & Email Delivery:** Generates hospital-branded PDF screening summaries (ReportLab) and emails them automatically.
- **AI Eye-Health Chatbot:** Answers common myopia and eye-care questions (powered by Groq).

### Doctor Portal
- **Patient Registry & Review Workflow:** View assigned patients, screening history, and `Reviewed` / `Pending` status.
- **Clinical Risk & Progression:** Uses 13 clinical and lifestyle features (including spherical equivalent `SPHEQ` and axial length `AL`) to predict clinical severity and 1-year refractive progression.
- **Retinal Fundus Computer Vision (PALM):**
  - **OpenCV Quality Gate:** Validates image format, resolution (`>= 100x100 px`), and non-blank contrast, then crops dark borders and applies CLAHE enhancement.
  - **EfficientNet-B0 (ONNX):** Classifies retinal fundus images as **PM** (Pathologic Myopia) or **Non-PM** with confidence scoring.
  - **Grad-CAM++ Explainability:** Highlights the exact retinal regions that influenced the AI prediction for doctor verification.
- **Clinical PDF Reports:** Generates downloadable clinical evaluation reports with fundus overlays and doctor sign-off notes.

### Security & Privacy
- **JWT Authentication + Google OAuth** with `sessionStorage` tokens and a **15-minute idle auto-logout**.
- **Doctor 2-Step MFA:** Doctors verify via email OTP on login and register via single-use email-bound invites or hospital staff code.
- **API Hardening:** Rate limiting, security headers (`CSP`, `HSTS`, `X-Frame-Options`), NoSQL operator sanitization, and MongoDB audit logs.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite, Tailwind CSS, React Router, Chart.js, Lucide Icons |
| **Backend** | FastAPI, Python 3.12, Motor (MongoDB Atlas), PyJWT, ReportLab, httpx |
| **Machine Learning** | XGBoost, Scikit-learn, Joblib |
| **Computer Vision** | PyTorch, ONNX Runtime, EfficientNet-B0, OpenCV, Grad-CAM++ |
| **Database & Hosting** | MongoDB Atlas, Vercel (Frontend), Render (Backend & ML Services) |

---

## Project Structure

```text
capstone/
├── Frontend/               # React + Vite web app
├── backend/                # FastAPI backend, auth, PDF reports, XGBoost models
├── ml/                     # EfficientNet-B0 training, ONNX export, Grad-CAM++ & port 8001 service
│   ├── checkpoints/        # Production ONNX & PyTorch weights
│   └── inference_service/  # FastAPI Computer Vision microservice
└── start-dev.ps1           # One-command local dev launcher (Windows PowerShell)
```

---

## Running Locally

### Quick Start (Windows)
```powershell
.\start-dev.ps1
```
This starts all three services locally:
- **Frontend:** `http://localhost:5173`
- **Backend API:** `http://localhost:8000`
- **ML / CV Service:** `http://localhost:8001`

### Manual Setup (3 Terminals)
1. **ML / CV Service (Port 8001):**
   ```powershell
   uvicorn ml.inference_service.main:app --host 127.0.0.1 --port 8001
   ```
2. **Backend API (Port 8000):**
   ```powershell
   cd backend
   pip install -r requirements.txt
   uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. **Frontend (Port 5173):**
   ```powershell
   cd Frontend
   npm install
   npm run dev
   ```

> Configure `backend/.env` from [`backend/.env.example`](backend/.env.example) before starting the backend locally.
