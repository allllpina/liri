// src/App.tsx
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/useAuth";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import ProjectFinance from "./pages/ProjectFinance";
import Dashboard from "./pages/Dashboard";
import Layout from "./components/Layout";
import RequireRole from "./components/project/RequireRole";
import ProjectView from "./pages/ProjectView";
import PageView from "./pages/PageView";
import ProjectAI from "./pages/ProjectAI";
import OAuthCallbackPage from "./pages/OAuthCallbackPage";
import { JobEventsProvider } from "./context/JobEventsContext";
import DocumentProject from "./pages/DocumentProject";

const PrivateRoute = () => {
  const { user, isLoading } = useAuth();
  if (isLoading)
    return (
      <div className="flex h-screen items-center justify-center">
        Loading...
      </div>
    );

  // Якщо юзер залогінений -> показуємо Layout (з Хедером)
  // Всі дочірні роути (Dashboard, ProjectView) будуть всередині Layout
  return user ? (
    <JobEventsProvider>
      <Layout />
    </JobEventsProvider>
  ) : (
    <Navigate to="/login" />
  );
};

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/oauth/callback" element={<OAuthCallbackPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* ЗАХИЩЕНА ЗОНА (всередині Layout) */}
          <Route element={<PrivateRoute />}>
            {/* 1. Головна: Дашборд */}
            <Route path="/" element={<Dashboard />} />

            {/* New from document logic */}
            <Route path="/new-from-document" element={<DocumentProject />} />

            {/* 2. Проект: Має свій Outlet для сторінок */}
            <Route path="/project/:projectId" element={<ProjectView />}>
              {/* 3. Сторінка: Відображається всередині ProjectView */}
              {/* Повний шлях буде: /project/123/page/456 */}
              <Route path="page/:pageId" element={<PageView />} />
              <Route
                path="finance"
                element={
                  <RequireRole minimum="owner">
                    <ProjectFinance />
                  </RequireRole>
                }
              />
              <Route
                path="ai-analytics"
                element={
                  <RequireRole minimum="editor">
                    <ProjectAI />
                  </RequireRole>
                }
              />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
