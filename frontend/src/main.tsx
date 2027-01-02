import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'

import { queryClient } from '@/api/queries'
import { App } from '@/app/App'
import { CrashGuard } from '@/app/CrashGuard'
import { Splash } from '@/brand/Splash'
import { LanguageProvider } from '@/i18n'
import { ConfirmProvider } from '@/ui/Dialog'
import { ToastProvider } from '@/ui/Toast'
import '@/styles/base.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <LanguageProvider>
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <ConfirmProvider>
            <BrowserRouter>
              <Splash>
                <CrashGuard>
                  <App />
                </CrashGuard>
              </Splash>
            </BrowserRouter>
          </ConfirmProvider>
        </ToastProvider>
      </QueryClientProvider>
    </LanguageProvider>
  </StrictMode>,
)
