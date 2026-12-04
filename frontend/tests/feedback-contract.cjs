const fs = require('node:fs')
const path = require('node:path')

const root = path.resolve(__dirname, '..', 'src')
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8')
const toast = read('components/Toast.tsx')
const errors = read('api/errors.ts')
const main = read('main.tsx')
const dialog = read('components/ConfirmationDialog.tsx')

for (const marker of ['MAX_VISIBLE = 3', 'sessionStorage', "role={role}", 'onMouseEnter', 'onFocus']) {
  if (!toast.includes(marker)) throw new Error(`Toast contract missing: ${marker}`)
}
for (const marker of ['error.status === 403', 'error.status === 409', 'error.status === 429', 'error.kind === \'network\'', 'No change was confirmed']) {
  if (!errors.includes(marker)) throw new Error(`Safe error mapping missing: ${marker}`)
}
for (const marker of ['<ToastProvider>', '<App />']) {
  if (!main.includes(marker)) throw new Error(`App-level provider missing: ${marker}`)
}
for (const marker of ['showModal()', 'cancelRef.current?.focus()', 'previousFocusRef.current?.focus()']) {
  if (!dialog.includes(marker)) throw new Error(`Confirmation focus behavior missing: ${marker}`)
}

console.log('feedback contract smoke passed')
