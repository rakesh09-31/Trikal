import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "@/contexts/AuthContext";
import { AppLoadingScreen } from "@/components/auth/AppLoadingScreen";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { AppShell } from "@/components/layout/AppShell";
import { AiIntelligencePage } from "@/pages/AiIntelligencePage";
import { AdminMarketplacePage } from "@/pages/AdminMarketplacePage";
import { AuthCallbackPage } from "@/pages/AuthCallbackPage";
import { BuyersPage } from "@/pages/BuyersPage";
import { CartCheckoutPage } from "@/pages/CartCheckoutPage";
import { CollaborationPage } from "@/pages/CollaborationPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DiscoverPage } from "@/pages/DiscoverPage";
import { DocumentReviewPage } from "@/pages/DocumentReviewPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { EvidenceGraphPage } from "@/pages/EvidenceGraphPage";
import { FinancePage } from "@/pages/FinancePage";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { HomeFeedPage } from "@/pages/HomeFeedPage";
import { IndustryNetworkPage } from "@/pages/IndustryNetworkPage";
import { InventoryPage } from "@/pages/InventoryPage";
import { LoginPage } from "@/pages/LoginPage";
import { LogisticsPage } from "@/pages/LogisticsPage";
import { MarketplacePage } from "@/pages/MarketplacePage";
import { OnboardingPage } from "@/pages/OnboardingPage";
import { OrganizationProfilePage } from "@/pages/OrganizationProfilePage";
import { OrdersPage } from "@/pages/OrdersPage";
import { ProductionPage } from "@/pages/ProductionPage";
import { QualityPage } from "@/pages/QualityPage";
import { ProductsPage } from "@/pages/ProductsPage";
import { ReceivablesPage } from "@/pages/ReceivablesPage";
import { ReconciliationPage } from "@/pages/ReconciliationPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { RequirementsPage } from "@/pages/RequirementsPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { RfqsPage } from "@/pages/RfqsPage";
import { ServicesPage } from "@/pages/ServicesPage";
import { TeamRolesPage } from "@/pages/TeamRolesPage";
import { TraceabilityPage } from "@/pages/TraceabilityPage";
import { TransactionDetailPage } from "@/pages/TransactionDetailPage";
import { TransactionsPage } from "@/pages/TransactionsPage";

const queryClient = new QueryClient();

function AppRouter() {
  const { isAppInitializing, initStatusMessage, initError, retryAuthInit } = useAuth();

  if (isAppInitializing) {
    return (
      <AppLoadingScreen
        message={initStatusMessage}
        error={initError}
        onRetry={retryAuthInit}
      />
    );
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/auth/callback" element={<AuthCallbackPage />} />

        <Route element={<ProtectedRoute requireOrganization={false} />}>
          <Route path="/onboarding" element={<OnboardingPage />} />
        </Route>

        <Route element={<ProtectedRoute requireOrganization={true} />}>
          <Route element={<AppShell />}>
            <Route path="/" element={<HomeFeedPage />} />
            <Route path="/marketplace" element={<MarketplacePage />} />
            <Route path="/cart" element={<CartCheckoutPage />} />
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/counterparties" element={<BuyersPage />} />
            <Route path="/chains" element={<TransactionsPage />} />
            <Route path="/chains/:chainId" element={<TransactionDetailPage />} />
            <Route path="/documents" element={<DocumentsPage />} />
            <Route path="/documents/:documentId/review" element={<DocumentReviewPage />} />
            <Route path="/evidence-graph" element={<EvidenceGraphPage />} />
            <Route path="/traceability" element={<TraceabilityPage />} />
            <Route path="/reconciliation" element={<ReconciliationPage />} />
            <Route path="/receivables" element={<ReceivablesPage />} />
            <Route path="/network" element={<IndustryNetworkPage />} />
            <Route path="/organization/profile" element={<OrganizationProfilePage />} />
            <Route path="/organization/team" element={<TeamRolesPage />} />
            <Route path="/admin/marketplace" element={<AdminMarketplacePage />} />
            <Route path="/admin/marketplace" element={<AdminMarketplacePage />} />
            <Route path="/products" element={<ProductsPage />} />
            <Route path="/services" element={<ServicesPage />} />
            <Route path="/inventory" element={<InventoryPage />} />
            <Route path="/requirements" element={<RequirementsPage />} />
            <Route path="/rfqs" element={<RfqsPage />} />
            <Route path="/orders" element={<OrdersPage />} />
            <Route path="/production" element={<ProductionPage />} />
            <Route path="/logistics" element={<LogisticsPage />} />
            <Route path="/quality" element={<QualityPage />} />
            <Route path="/quality/plans" element={<QualityPage initialTab="plans" />} />
            <Route path="/quality/inspections" element={<QualityPage initialTab="inspections" />} />
            <Route path="/quality/ncrs" element={<QualityPage initialTab="ncrs" />} />
            <Route path="/quality/quarantine" element={<QualityPage initialTab="quarantine" />} />
            <Route path="/quality/capa" element={<QualityPage initialTab="capa" />} />
            <Route path="/quality/disputes" element={<QualityPage initialTab="disputes" />} />
            <Route path="/finance" element={<FinancePage />} />
            <Route path="/finance/invoices" element={<FinancePage initialTab="invoices" />} />
            <Route path="/finance/receivables" element={<FinancePage initialTab="receivables" />} />
            <Route path="/finance/payables" element={<FinancePage initialTab="payables" />} />
            <Route path="/finance/payments" element={<FinancePage initialTab="payments" />} />
            <Route path="/finance/adjustments" element={<FinancePage initialTab="adjustments" />} />
            <Route path="/finance/reminders" element={<FinancePage initialTab="reminders" />} />
            <Route path="/messages" element={<CollaborationPage initialTab="messages" />} />
            <Route path="/tasks" element={<CollaborationPage initialTab="tasks" />} />
            <Route path="/approvals" element={<CollaborationPage initialTab="approvals" />} />
            <Route path="/notifications" element={<CollaborationPage initialTab="notifications" />} />
            <Route path="/activity" element={<CollaborationPage initialTab="activity" />} />
            <Route path="/ai-assistant" element={<AiIntelligencePage initialTab="assistant" />} />
            <Route path="/analytics" element={<AiIntelligencePage initialTab="analytics" />} />
            <Route path="/risks" element={<AiIntelligencePage initialTab="risks" />} />
            <Route path="/ai-reports" element={<AiIntelligencePage initialTab="predictions" />} />
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <AppRouter />
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
