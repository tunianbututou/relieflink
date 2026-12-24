import { http } from '../api'

export async function downloadCertificatePdf(cert: any, _userName?: string) {
  if (!cert?.cert_no) throw new Error('缺少证书编号')
  const res = await http.get('/exports', {
    params: { type: 'certificate', format: 'pdf', cert_no: cert.cert_no },
    responseType: 'blob',
  })
  const blob = new Blob([res.data], { type: 'application/pdf' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `驰援云桥荣誉证书_${cert.cert_no}.pdf`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}
