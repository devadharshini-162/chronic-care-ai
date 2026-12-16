import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "../components/Layout";
import { DemoDashboardPage } from "../features/demo/DemoDashboardPage";
import { DemoLayout } from "../features/demo/DemoLayout";
import { DemoPlaceholderPage } from "../features/demo/DemoPlaceholderPage";
import { DoctorWorkspacePage } from "../features/doctor-dashboard/DoctorWorkspacePage";
import { PatientSummaryPage } from "../features/patient-summary/PatientSummaryPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Navigate to="/doctor" replace />} />
        <Route path="/doctor" element={<DoctorWorkspacePage />} />
        <Route path="/patient" element={<PatientSummaryPage />} />
      </Route>
      <Route path="/demo" element={<DemoLayout />}>
        <Route index element={<DemoDashboardPage />} />
        <Route
          path="patient"
          element={
            <DemoPlaceholderPage
              title="Patient Profile"
              description="Synthetic pseudonymous patient observations and unit-normalized as-of snapshots."
            />
          }
        />
        <Route
          path="assessment"
          element={
            <DemoPlaceholderPage
              title="New Assessment"
              description="Configure an as-of assessment date and run deterministic applicability checks."
            />
          }
        />
        <Route
          path="review"
          element={
            <DemoPlaceholderPage
              title="Recommendation Review"
              description="Inspect APPLICABLE, NOT_APPLICABLE, UNKNOWN, and co-applicability findings."
            />
          }
        />
        <Route
          path="evidence"
          element={
            <DemoPlaceholderPage
              title="Evidence Explorer"
              description="Browse version-bound guideline spans (G01, G03, G04, G05; G02 excluded)."
            />
          }
        />
        <Route
          path="history"
          element={
            <DemoPlaceholderPage
              title="Assessment History"
              description="Replay past evaluations with frozen RO versions and snapshot payloads."
            />
          }
        />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
