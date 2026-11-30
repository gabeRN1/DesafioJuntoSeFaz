import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { Header } from "./shared/ui/Header";
import { useAuth } from "./shared/auth/AuthContext";
import { CatalogPage } from "./features/catalogo/CatalogPage";
import { GamePage } from "./features/jogo/GamePage";
import { LoginPage } from "./features/auth/LoginPage";
import { RegisterPage } from "./features/auth/RegisterPage";
import { CheckoutPage } from "./features/checkout/CheckoutPage";
import { PaymentPage } from "./features/checkout/PaymentPage";
import { OrdersPage } from "./features/pedidos/OrdersPage";
import { AdminPage } from "./features/admin/AdminPage";
import { NotFoundPage } from "./shared/ui/NotFoundPage";
import { PageSkeleton } from "./shared/ui/Skeletons";

function Protected() {
  const { user, isReady, sessionExpired } = useAuth();
  const location = useLocation();

  if (!isReady) {
    return <PageSkeleton />;
  }

  if (!user) {
    return (
      <Navigate
        to="/entrar"
        state={{ from: `${location.pathname}${location.search}`, expired: sessionExpired }}
        replace
      />
    );
  }

  return <Outlet />;
}

function AdminOnly() {
  const { isAdmin, isReady } = useAuth();

  if (!isReady) {
    return <PageSkeleton />;
  }

  // O servidor confere a permissão de todo modo; aqui é só para não mostrar a página.
  if (!isAdmin) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}

export function App() {
  return (
    <>
      <a href="#main" className="skip-link">
        Pular para o conteúdo
      </a>
      <Header />
      <main id="main" style={{ maxWidth: "var(--page-max)", margin: "0 auto", padding: "var(--sp-4)" }}>
        <Routes>
          <Route path="/" element={<CatalogPage />} />
          <Route path="/jogo/:id" element={<GamePage />} />
          <Route path="/entrar" element={<LoginPage />} />
          <Route path="/criar-conta" element={<RegisterPage />} />
          <Route element={<Protected />}>
            <Route path="/comprar/:id" element={<CheckoutPage />} />
            <Route path="/pedido/:id" element={<PaymentPage />} />
            <Route path="/pedidos" element={<OrdersPage />} />
            <Route element={<AdminOnly />}>
              <Route path="/operacao" element={<AdminPage />} />
            </Route>
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
    </>
  );
}
