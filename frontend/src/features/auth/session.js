export const getStoredSession = () => {
  try {
    const user = JSON.parse(sessionStorage.getItem('nexus-demo-user') || 'null')
    return user?.username
      ? { uniqueID: user.uniqueID, username: user.username, isAdmin: Boolean(user.isAdmin) }
      : null
  } catch {
    sessionStorage.removeItem('nexus-demo-user')
    return null
  }
}

export const storeSession = ({ uniqueID, username, isAdmin = false }) => {
  sessionStorage.setItem(
    'nexus-demo-user',
    JSON.stringify({ uniqueID, username, isAdmin: Boolean(isAdmin) }),
  )
}

export const clearStoredSession = () => {
  sessionStorage.removeItem('nexus-demo-user')
}