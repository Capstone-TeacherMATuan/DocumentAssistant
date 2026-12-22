export default function LibraryWidget({ lang = 'vi' }: { lang?: 'vi' | 'en' }) {
  const docs = [
    'Retrieval-Augmented Generation (Lewis et al., 2020)',
    'Attention Is All You Need (Vaswani et al., 2017)',
    'Quản lý tài liệu nghiên cứu tiếng Việt (Unicode Test)'
  ];
  return (
    <div style={{ padding: 12, border: '1px solid #2563eb', borderRadius: 8 }}>
      <h4>{lang === 'vi' ? 'Thư viện tài liệu (Remote 1)' : 'Document Library (Remote 1)'}</h4>
      <ul>{docs.map((d, i) => <li key={i}>{d}</li>)}</ul>
    </div>
  );
}