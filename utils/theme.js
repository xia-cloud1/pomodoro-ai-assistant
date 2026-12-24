// 主题（暗黑模式）工具：H5 通过给 <html> 加 .dark 类切换 CSS 变量
const THEME_KEY = 'theme'

export function getTheme() {
	return uni.getStorageSync(THEME_KEY) || 'light'
}

// uni-app 的部分 API 在某些页面/端会返回 rejected Promise，这里只同步外观、不关心结果
function safeCall(fn) {
	try {
		const r = fn()
		if (r && typeof r.catch === 'function') r.catch(() => {})
	} catch (e) { /* 非 tabBar 页等场景忽略 */ }
}

export function applyTheme(theme) {
	const dark = theme === 'dark'
	// App/小程序端可用 theme.json 原生暗色，此处仅 H5 生效
	if (typeof document !== 'undefined' && document.documentElement) {
		document.documentElement.classList.toggle('dark', dark)
	}
	if (typeof uni === 'undefined') return
	// 同步原生导航栏与底部标签栏配色（各端支持程度不同，失败静默忽略）
	safeCall(() => uni.setNavigationBarColor({
		frontColor: dark ? '#ffffff' : '#000000',
		backgroundColor: dark ? '#1d1d28' : '#ffffff',
		animation: { duration: 0, timingFunc: 'linear' }
	}))
	safeCall(() => uni.setTabBarStyle({
		color: dark ? '#7d7d8c' : '#9a9aa8',
		selectedColor: dark ? '#ff7b6b' : '#f25a4a',
		backgroundColor: dark ? '#1d1d28' : '#ffffff',
		borderStyle: dark ? 'white' : 'black'
	}))
}

export function setTheme(theme) {
	uni.setStorageSync(THEME_KEY, theme)
	applyTheme(theme)
}
