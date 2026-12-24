<template>
	<view class="page">
		<view class="card user">
			<view class="user-top">
				<view class="avatar">{{ avatarText }}</view>
				<view class="user-info">
					<text class="name">{{ user.username || t('user') }}</text>
					<text class="lv">Lv.{{ summary.level || 0 }} · {{ summary.points || 0 }} {{ t('pointsUnit') }}</text>
				</view>
			</view>
			<view class="progress-bg">
				<view class="progress" :style="{ width: (summary.progressPercent || 0) + '%' }"></view>
			</view>
			<text class="pts">{{ summary.points || 0 }} {{ t('pointsUnit') }} · {{ t('toNext') }} {{ summary.pointsToNextLevel || 0 }}</text>
		</view>

		<view class="card">
			<view class="checkin-head">
				<view class="checkin-streak">
					<text class="streak-icon">🔥</text>
					<text class="sec-title no-margin">{{ t('checkinStreak', { n: checkin.streakDays || 0 }) }}</text>
				</view>
			</view>
			<button v-if="!checkin.checkedToday" class="btn-primary" @click="doCheckin">{{ t('checkinToday') }}</button>
			<view v-else class="checked">{{ t('checkedToday') }}</view>
			<picker mode="date" :end="today" @change="onMakeup">
				<view class="makeup">{{ t('makeupCheckin') }}</view>
			</picker>
		</view>

		<view class="card">
			<text class="sec-title">{{ t('energyTitle') }}</text>
			<view class="stars">
				<text v-for="n in 5" :key="n" :class="['star', energy.energyLevel >= n ? 'on' : '']" @click="energy.energyLevel = n">{{ energyEmojis[n - 1] }}</text>
			</view>
			<input class="input" v-model="energy.mood" :placeholder="t('moodPlaceholder')" placeholder-class="ph" />
			<button class="btn-primary" @click="doSaveEnergy">{{ t('saveEnergy') }}</button>
		</view>

		<view class="card menu">
			<view class="menu-item" @click="go('/pages/rank/rank')">
				<view class="menu-label"><text class="mi-icon">🏆</text><text>{{ t('rank') }}</text></view>
				<text class="arrow">›</text>
			</view>
			<view class="menu-item" @click="go('/pages/ai/ai')">
				<view class="menu-label"><text class="mi-icon">🤖</text><text>{{ t('aiReport') }}</text></view>
				<text class="arrow">›</text>
			</view>
			<view class="menu-item" @click="go('/pages/achievement/achievement')">
				<view class="menu-label"><text class="mi-icon">🎖️</text><text>{{ t('achievements') }}</text></view>
				<text class="arrow">›</text>
			</view>
			<view class="menu-item" @click="go('/pages/share/share')">
				<view class="menu-label"><text class="mi-icon">🖼️</text><text>{{ t('sharePoster') }}</text></view>
				<text class="arrow">›</text>
			</view>
			<view class="menu-item" @click="doExport">
				<view class="menu-label"><text class="mi-icon">📤</text><text>{{ t('exportData') }}</text></view>
				<text class="arrow">›</text>
			</view>
			<view class="menu-item">
				<view class="menu-label"><text class="mi-icon">🌙</text><text>{{ t('darkMode') }}</text></view>
				<switch :checked="isDark" @change="onThemeChange" color="#f25a4a" />
			</view>
			<view class="menu-item">
				<view class="menu-label"><text class="mi-icon">🌐</text><text>{{ t('language') }}</text></view>
				<view class="lang-opts"><text :class="['lang-opt', lang === 'zh' ? 'on' : '']" @click="onLang('zh')">中文</text><text :class="['lang-opt', lang === 'en' ? 'on' : '']" @click="onLang('en')">English</text></view>
			</view>
			<view class="menu-item danger" @click="doDelete">
				<view class="menu-label"><text class="mi-icon">⚠️</text><text>{{ t('deleteAccount') }}</text></view>
				<text class="arrow">›</text>
			</view>
		</view>

		<button class="logout" @click="logout">{{ t('logoutBtn') }}</button>

		<!-- 注销确认弹窗（危险操作：确认按钮红色） -->
		<mask-dialog :show="showDelete" :title="t('deleteAccountTitle')"
			:cancel-text="t('cancel')" :confirm-text="t('confirmDelete')" confirm-type="danger"
			@close="showDelete = false" @confirm="confirmDelete">
			<text class="d-tip">{{ t('deleteAccountTip') }}</text>
			<input class="input" v-model="deletePwd" password :placeholder="t('deleteAccountPlaceholder')" placeholder-class="ph" />
		</mask-dialog>
	</view>
</template>

<script>
	import { pointsSummary } from '../../api/points.js'
	import { checkinStatus, checkin, makeupCheckin } from '../../api/checkin.js'
	import { saveEnergy, getEnergy } from '../../api/energy.js'
	import { deleteAccount, exportPersonalData } from '../../api/user.js'
	import { getTheme, setTheme } from '../../utils/theme.js'
	import { getLang, setLang } from '../../utils/i18n.js'
	import { clearApiCache } from '../../utils/apiCache.js'
	import { clearOfflineQueueForCurrentUser } from '../../utils/request.js'

	export default {
		data() {
			return {
				user: {},
				summary: {},
				checkin: {},
				energy: { energyLevel: null, mood: '' },
				energyEmojis: ['😫', '😕', '😐', '🙂', '😄'],
				showDelete: false,
				deletePwd: '',
				isDark: false,
				lang: '',
				today: ''
			}
		},
		computed: {
			avatarText() {
				const name = (this.user.username || '').trim()
				return name ? name.slice(0, 1).toUpperCase() : '🍅'
			}
		},
		onShow() {
			if (!uni.getStorageSync('accessToken')) {
				uni.reLaunch({ url: '/pages/login/login' })
				return
			}
			this.user = JSON.parse(uni.getStorageSync('user') || '{}')
			this.isDark = getTheme() === 'dark'
			this.lang = getLang()
			this.today = this.todayStr()
			this.load()
		},
		methods: {
			todayStr() {
				const d = new Date()
				const p = (n) => (n < 10 ? '0' + n : '' + n)
				return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate())
			},
			load() {
				pointsSummary().then((d) => { this.summary = d || {} }).catch(() => {})
				checkinStatus().then((d) => { this.checkin = d || {} }).catch(() => {})
				// 回显今天的精力自评，避免重进页面变空白后覆盖已有记录
				getEnergy().then((d) => {
					if (d) this.energy = { energyLevel: d.energyLevel || null, mood: d.mood || '' }
				}).catch(() => {})
			},
			doCheckin() {
				checkin().then((d) => {
					if (d && d.queued) {
						// 离线：乐观点亮今日打卡，联网后队列会自动重放
						this.checkin = {
							...(this.checkin || {}),
							checkedToday: true,
							streakDays: (this.checkin.streakDays || 0) + 1
						}
						uni.showToast({ title: this.t('offlineQueued'), icon: 'none' })
						return
					}
					uni.showToast({ title: this.t('checkinSuccess'), icon: 'none' })
					this.load()
				}).catch(() => {})
			},
			onMakeup(e) {
				const date = e.detail.value
				if (!date) return
				makeupCheckin(date).then((d) => {
					if (d && d.queued) {
						uni.showToast({ title: this.t('offlineQueued'), icon: 'none' })
						return
					}
					uni.showToast({ title: this.t('makeupDone'), icon: 'none' })
					this.load()
				}).catch(() => {})
			},
			doSaveEnergy() {
				if (!this.energy.energyLevel) {
					uni.showToast({ title: this.t('needEnergyLevel'), icon: 'none' })
					return
				}
				saveEnergy({ energyLevel: this.energy.energyLevel, mood: this.energy.mood })
					.then((d) => {
						uni.showToast({
							title: this.t(d && d.queued ? 'offlineQueued' : 'saved'),
							icon: 'none'
						})
					})
					.catch(() => {})
			},
			go(url) {
				uni.navigateTo({ url })
			},
			doExport() {
				exportPersonalData().then(() => {
					uni.showToast({ title: this.t('exported'), icon: 'none' })
				}).catch(() => {
					uni.showToast({ title: this.t('exportFailed'), icon: 'none' })
				})
			},
			onThemeChange(e) {
				this.isDark = e.detail.value
				setTheme(this.isDark ? 'dark' : 'light')
			},
			onLang(l) {
				if (this.lang === l) return
				this.lang = l
				setLang(l)
			},
			doDelete() {
				this.showDelete = true
				this.deletePwd = ''
			},
			confirmDelete() {
				if (!this.deletePwd) {
					uni.showToast({ title: this.t('needPassword'), icon: 'none' })
					return
				}
				deleteAccount(this.deletePwd).then(() => {
					// 账号已删除，待同步的队列不能再重放（否则只会 401）
					clearOfflineQueueForCurrentUser()
					uni.showToast({ title: this.t('accountDeleted'), icon: 'none' })
					setTimeout(() => this.logout(), 800)
				}).catch(() => {})
			},
			logout() {
				uni.removeStorageSync('accessToken')
				uni.removeStorageSync('refreshToken')
				uni.removeStorageSync('user')
				clearApiCache()
				uni.reLaunch({ url: '/pages/login/login' })
			}
		}
	}
</script>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		padding: 30rpx 30rpx 150rpx;
	}
	.card {
		background: var(--card);
		border-radius: 28rpx;
		padding: 30rpx;
		margin-bottom: 24rpx;
		box-shadow: var(--shadow-sm);
	}
	.user {
		display: flex;
		flex-direction: column;
	}
	.user-top {
		display: flex;
		align-items: center;
	}
	.avatar {
		width: 104rpx;
		height: 104rpx;
		border-radius: 50%;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		color: #ffffff;
		font-size: 46rpx;
		font-weight: bold;
		display: flex;
		align-items: center;
		justify-content: center;
		margin-right: 24rpx;
		flex-shrink: 0;
		box-shadow: 0 10rpx 24rpx rgba(242, 90, 74, 0.28);
	}
	.user-info {
		flex: 1;
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.name {
		font-size: 38rpx;
		font-weight: bold;
		color: var(--text);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.lv {
		font-size: 24rpx;
		color: var(--primary);
		background: var(--primary-light);
		align-self: flex-start;
		padding: 4rpx 16rpx;
		border-radius: 20rpx;
		margin-top: 10rpx;
		font-weight: bold;
	}
	.progress-bg {
		height: 16rpx;
		background: var(--fill);
		border-radius: 8rpx;
		margin-top: 24rpx;
		overflow: hidden;
	}
	.progress {
		height: 100%;
		background-color: var(--primary);
		background-image: linear-gradient(90deg, #ff9f7a 0%, #f25a4a 100%);
		border-radius: 8rpx;
	}
	.pts {
		font-size: 24rpx;
		color: var(--text3);
		margin-top: 14rpx;
	}
	.sec-title {
		font-size: 30rpx;
		font-weight: bold;
		color: var(--text);
		display: block;
		margin-bottom: 20rpx;
	}
	.sec-title.no-margin {
		margin-bottom: 0;
	}
	.checkin-head {
		margin-bottom: 24rpx;
	}
	.checkin-streak {
		display: flex;
		align-items: center;
	}
	.streak-icon {
		font-size: 34rpx;
		margin-right: 10rpx;
	}
	.btn-primary {
		height: 88rpx;
		line-height: 88rpx;
		padding: 0;
		margin: 0;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		color: #ffffff;
		border-radius: 44rpx;
		font-size: 30rpx;
		font-weight: bold;
		box-shadow: 0 10rpx 24rpx rgba(242, 90, 74, 0.26);
	}
	.checked {
		height: 88rpx;
		line-height: 88rpx;
		text-align: center;
		font-size: 30rpx;
		font-weight: bold;
		color: var(--success);
		background: var(--bg);
		border-radius: 44rpx;
	}
	.makeup {
		font-size: 26rpx;
		color: var(--primary);
		margin-top: 24rpx;
		text-align: center;
	}
	.stars {
		display: flex;
		justify-content: space-between;
		gap: 16rpx;
		margin-bottom: 24rpx;
	}
	.star {
		flex: 1;
		height: 88rpx;
		line-height: 88rpx;
		text-align: center;
		border-radius: 24rpx;
		background: var(--bg);
		border: 2rpx solid transparent;
		font-size: 40rpx;
		opacity: 0.55;
	}
	.star.on {
		background: var(--primary-light);
		border-color: var(--primary);
		opacity: 1;
	}
	.input {
		height: 88rpx;
		background: var(--bg);
		border: 2rpx solid var(--border);
		border-radius: 20rpx;
		padding: 0 24rpx;
		margin-bottom: 24rpx;
		font-size: 28rpx;
		box-sizing: border-box;
	}
	.ph {
		color: var(--text4);
	}
	.menu {
		padding: 8rpx 30rpx;
	}
	.menu-item {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 28rpx 0;
		border-bottom: 1rpx solid var(--border-light);
		font-size: 30rpx;
		color: var(--text);
	}
	.menu-item:last-child {
		border-bottom: none;
	}
	.menu-label {
		display: flex;
		align-items: center;
	}
	.mi-icon {
		font-size: 32rpx;
		margin-right: 18rpx;
	}
	.arrow {
		color: var(--text4);
		font-size: 36rpx;
	}
	.lang-opts {
		display: flex;
		align-items: center;
	}
	.lang-opt {
		font-size: 24rpx;
		color: var(--text3);
		padding: 8rpx 20rpx;
		border-radius: 20rpx;
		margin-left: 12rpx;
		background: var(--bg);
	}
	.lang-opt.on {
		color: var(--primary);
		background: var(--primary-light);
		font-weight: bold;
	}
	.logout {
		margin-top: 12rpx;
		height: 88rpx;
		line-height: 88rpx;
		padding: 0;
		background: var(--card);
		color: var(--danger);
		border-radius: 44rpx;
		font-size: 30rpx;
		font-weight: bold;
		box-shadow: var(--shadow-sm);
	}
	.menu-item.danger {
		color: var(--danger);
	}
	/* 注销弹窗的说明文字（弹窗外壳样式已收敛到 components/mask-dialog） */
	.d-tip {
		font-size: 26rpx;
		color: var(--text3);
		display: block;
		text-align: center;
		margin: 0 0 28rpx;
		line-height: 1.6;
	}
</style>
