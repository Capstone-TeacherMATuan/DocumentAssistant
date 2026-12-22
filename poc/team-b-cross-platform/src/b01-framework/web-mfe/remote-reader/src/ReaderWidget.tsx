export default function ReaderWidget({ lang = 'vi' }: { lang?: 'vi' | 'en' }) {
  return (
    <div style={{ padding: 12, border: '1px solid #16a34a', borderRadius: 8 }}>
      <h4>{lang === 'vi' ? 'Trình đọc & Chú thích (Remote 2)' : 'PDF Reader & Annotation (Remote 2)'}</h4>
      <p>{lang === 'vi' ? 'Mô-đun độc lập sẵn sàng kết nối B02.' : 'Independent module ready for B02.'}</p>
    </div>
  );
}