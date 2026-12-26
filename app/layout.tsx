import type { ReactNode } from 'react';

// Only the 404 page uses this. The site itself is public/index.html.
export const metadata = { title: 'Jordan Campbell' };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body style={{ margin: 0, background: '#bfbeba', color: '#141414', font: '16px/1.5 Geist, Helvetica, Arial, sans-serif' }}>{children}</body>
    </html>
  );
}
