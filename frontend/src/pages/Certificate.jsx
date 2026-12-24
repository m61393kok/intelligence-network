import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Printer } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function Certificate() {
  const { certId } = useParams();
  const [c, setC] = useState(null);
  const [err, setErr] = useState('');
  useEffect(() => { fetch(`${API}/public/certificates/${certId}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error('Certificate not found')))).then(setC).catch((e) => setErr(e.message)); }, [certId]);
  if (err) return <div className="min-h-screen bg-black text-white flex items-center justify-center" data-testid="certificate-error">{err}</div>;
  if (!c) return <div className="min-h-screen bg-black text-zinc-500 flex items-center justify-center">Loading…</div>;
  const date = new Date(c.issued_at).toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' });
  return (
    <div className="min-h-screen bg-zinc-900 py-10 px-4 print:p-0 print:bg-white" data-testid="certificate-page">
      <style>{'@media print { @page { size: landscape; margin: 0 } nav, header, footer { display: none !important } }'}</style>
      <div className="max-w-5xl mx-auto flex justify-end mb-4 print:hidden">
        <button type="button" onClick={() => window.print()} className="bg-white text-black h-10 px-5 text-[11px] uppercase tracking-[0.25em] font-semibold flex items-center gap-2" data-testid="certificate-print"><Printer className="w-4 h-4" />Print or save PDF</button>
      </div>
      <div className="max-w-5xl mx-auto aspect-[1.414] bg-white text-black p-[5%] border-[10px] border-black outline outline-1 outline-black outline-offset-[-22px] flex flex-col items-center justify-between text-center" data-testid="certificate-sheet">
        <div>
          <p className="text-[11px] tracking-[0.5em] font-semibold">WALL STREET TERMINAL INSTITUTE (WSTI)</p>
          <p className="text-[10px] tracking-[0.3em] text-zinc-500 mt-2">Your Future Begins on Wall Street.</p>
        </div>
        <div>
          <p className="text-4xl sm:text-5xl font-bold tracking-tight">Certificate of Completion</p>
          <p className="mt-8 text-sm text-zinc-600">This certifies that</p>
          <p className="text-3xl sm:text-4xl mt-3 font-serif italic" data-testid="certificate-name">{c.name}</p>
          <p className="mt-6 text-sm text-zinc-600">has completed the WSTI online course</p>
          <p className="text-xl sm:text-2xl font-semibold mt-2" data-testid="certificate-course">{c.course_title}</p>
          <p className="mt-3 text-xs text-zinc-500">passing all {c.lessons} lesson quizzes</p>
        </div>
        <div className="w-full flex justify-between items-end text-left text-[11px]">
          <div><p className="font-semibold">{date}</p><p className="text-zinc-500 border-t border-black pt-1 mt-1">Date issued</p></div>
          <p className="max-w-sm text-[9px] text-zinc-500 text-center leading-snug">Certifies completion of a WSTI online course only. It is not a licence, registration, professional designation or official exam result, and is not issued or endorsed by any regulator or exam provider.</p>
          <div className="text-right"><p className="font-mono font-semibold" data-testid="certificate-id">{c.cert_id}</p><p className="text-zinc-500 border-t border-black pt-1 mt-1">Verify at wallstreetterminal.tv/certificate/{c.cert_id}</p></div>
        </div>
      </div>
    </div>
  );
}
