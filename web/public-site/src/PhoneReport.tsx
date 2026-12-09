import { useEffect, useState } from "react";
import QRCode from "qrcode";

/** Bottom-right button on the map. On a computer it opens a QR card (a report needs a phone camera and GPS); on a phone
 *  the tab bar already has Report, so this is hidden there by CSS. */
export default function PhoneReport() {
  const [open, setOpen] = useState(false);
  const [qr, setQr] = useState("");
  const link = `${location.origin}${location.pathname}#/report`;
  useEffect(() => {
    if (open && !qr) QRCode.toDataURL(link, { margin: 1, width: 200 }).then(setQr).catch(() => setQr(""));
  }, [open, qr, link]);
  return (
    <div className="phonereport">
      {open && (
        <div className="qrcard" role="dialog" aria-label="Report from your phone">
          <button className="qrclose" aria-label="Close" onClick={() => setOpen(false)}>✕</button>
          <h3>Report from your phone</h3>
          <p>A report needs a photo taken at the spot and your exact location. Scan this code to open EcoVision on your phone.</p>
          {qr ? <img src={qr} alt="QR code that opens the report page" width={160} height={160} /> : <div className="qrwait" />}
        </div>
      )}
      <button className="fab" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="7" y="2.5" width="10" height="19" rx="2.2" /><path d="M11 18.5h2" /></svg>
        Report from your phone
      </button>
    </div>
  );
}
