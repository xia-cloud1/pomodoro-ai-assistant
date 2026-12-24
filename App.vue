<script>
	import { getTheme, applyTheme } from './utils/theme.js'
	import { syncTabBar } from './utils/i18n.js'
	import { initOfflineQueue, flushOfflineQueue } from './utils/request.js'
	export default {
		onLaunch: function() {
			applyTheme(getTheme())
			syncTabBar()
			// 监听网络恢复；启动时若本地还有待同步的写操作，先尝试一次静默同步
			initOfflineQueue()
			flushOfflineQueue({ silent: true })
			console.log('App Launch')
		},
		onShow: function() {
			flushOfflineQueue({ silent: true })
			console.log('App Show')
		},
		onHide: function() {
			console.log('App Hide')
		}
	}
</script>

<style>
	/* 全局主题变量：亮色默认，html.dark 切换暗色（仅 H5，App/小程序靠下面 page 上的亮色变量） */
	/* #ifdef H5 */
	:root {
		--bg: #f6f5f8;
		--card: #ffffff;
		--text: #2b2b35;
		--text2: #626270;
		--text3: #9a9aa8;
		--text4: #c4c4d0;
		--border: #ececf2;
		--border-light: #f4f4f8;
		--fill: #f0f0f0;
		--primary: #f25a4a;
		--primary-dark: #d9483a;
		--primary-light: #fff0ed;
		--accent: #ff9f43;
		--success: #2fb344;
		--warning: #f0a020;
		--danger: #e05050;
		--shadow: 0 8rpx 28rpx rgba(43, 43, 69, 0.08);
		--shadow-sm: 0 4rpx 14rpx rgba(43, 43, 69, 0.05);
		--gradient: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		--gradient-green: linear-gradient(135deg, #4fd17a 0%, #2fb344 100%);
	}
	:root.dark {
		--bg: #121218;
		--card: #1d1d28;
		--text: #ececf1;
		--text2: #b4b4c0;
		--text3: #7d7d8c;
		--text4: #55555f;
		--border: #2c2c3a;
		--border-light: #252533;
		--fill: #2a2a38;
		--primary: #ff7b6b;
		--primary-dark: #f25a4a;
		--primary-light: #35211f;
		--accent: #ffb05c;
		--success: #4fd17a;
		--warning: #ffb05c;
		--danger: #ff6b6b;
		--shadow: 0 8rpx 28rpx rgba(0, 0, 0, 0.35);
		--shadow-sm: 0 4rpx 14rpx rgba(0, 0, 0, 0.25);
		--gradient: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		--gradient-green: linear-gradient(135deg, #4fd17a 0%, #2fb344 100%);
	}
	/* #endif */
	/* #ifndef H5 */
	/* 小程序不支持 :root（编译产物 app.wxss 会原样输出、选择器匹配不到任何节点），
	   导致所有 var(--*) 取不到值、连亮色都不对。变量定义在 page 上，H5 仍走上面的 :root。 */
	page {
		--bg: #f6f5f8;
		--card: #ffffff;
		--text: #2b2b35;
		--text2: #626270;
		--text3: #9a9aa8;
		--text4: #c4c4d0;
		--border: #ececf2;
		--border-light: #f4f4f8;
		--fill: #f0f0f0;
		--primary: #f25a4a;
		--primary-dark: #d9483a;
		--primary-light: #fff0ed;
		--accent: #ff9f43;
		--success: #2fb344;
		--warning: #f0a020;
		--danger: #e05050;
		--shadow: 0 8rpx 28rpx rgba(43, 43, 69, 0.08);
		--shadow-sm: 0 4rpx 14rpx rgba(43, 43, 69, 0.05);
		--gradient: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		--gradient-green: linear-gradient(135deg, #4fd17a 0%, #2fb344 100%);
	}
	/* #endif */
	page {
		background-color: var(--bg);
		color: var(--text);
		font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif;
	}
	/* 去除 button 默认边框，统一由各页面/组件自己控制圆角与阴影。
	   H5 会把 <button> 编译成 <uni-button>，两个选择器都要写；
	   默认的 ::after 伪元素带 200% 尺寸与边框，用 !important 压过 uni 基础样式。 */
	button::after,
	button::before,
	uni-button::after,
	uni-button::before {
		display: none !important;
		border: none !important;
	}
</style>
