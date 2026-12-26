export default function NotFound() {
  return (
    <main style={{ minHeight: '100svh', display: 'grid', placeContent: 'center', justifyItems: 'center', gap: 24, padding: 24, boxSizing: 'border-box', textAlign: 'center' }}>
      <h1 style={{ margin: 0, fontSize: 40, letterSpacing: '-.03em', lineHeight: 1.04 }}>Nothing here</h1>
      <a href="/" style={{ background: '#141414', color: '#fff', padding: '12px 20px', borderRadius: 6, fontWeight: 600, textDecoration: 'none' }}>
        Back to me
      </a>
    </main>
  );
}
