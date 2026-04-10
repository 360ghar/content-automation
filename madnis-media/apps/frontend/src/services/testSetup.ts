const storage: Record<string, string> = {}

const localStorageMock = {
  getItem(key: string) {
    return Object.prototype.hasOwnProperty.call(storage, key) ? storage[key] : null
  },
  setItem(key: string, value: string) {
    storage[key] = value
  },
  removeItem(key: string) {
    delete storage[key]
  },
  clear() {
    Object.keys(storage).forEach((key) => delete storage[key])
  },
}

Object.defineProperty(globalThis, 'localStorage', {
  value: localStorageMock,
  writable: true,
})

Object.defineProperty(globalThis, 'window', {
  value: {
    location: {
      href: '',
    },
  },
  writable: true,
})
