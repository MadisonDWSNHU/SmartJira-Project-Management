// Shared palette for component props, charts, and global CSS variables.
export const SmartColors = {
  SmartRed: '#a52121',
  SmartGreen: '#1bb99f',
} as const

export type SmartColor = keyof typeof SmartColors

// Universal task status colors
export const UniColors = {
  'Uni-In-Progress': '#2da9fa',
  'Uni-Completed': '#68e9b0',
  'Uni-Blocked': '#ff6b78',
  'Uni-Open': '#facc15',
  'Uni-Cancelled': '#9e9e9e',
} as const

export type UniColor = keyof typeof UniColors

export const SmartBtnBackground = 'linear-gradient(135deg, #69b7ee, #1f6da8)'
