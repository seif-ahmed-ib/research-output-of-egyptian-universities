import type { Metadata, Viewport } from 'next'
import { AppShell } from '@/components/shell/app-shell'
import './fonts.css'
import './globals.css'

export const metadata: Metadata = {
  title: 'Egyptian Research Atlas — Research Command Center',
  description:
    'Research intelligence and data wrangling laboratory for Egyptian university publications: pipeline, digital twin, collaboration network, and validation evidence.',
  generator: 'v0.app',
  icons: {
    icon: [
      { url: '/icon-light-32x32.png', media: '(prefers-color-scheme: light)' },
      { url: '/icon-dark-32x32.png', media: '(prefers-color-scheme: dark)' },
      { url: '/icon.svg', type: 'image/svg+xml' },
    ],
    apple: '/apple-icon.png',
  },
}

export const viewport: Viewport = {
  colorScheme: 'dark',
  themeColor: '#07101d',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" className="bg-background">
      <body className="antialiased">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  )
}
