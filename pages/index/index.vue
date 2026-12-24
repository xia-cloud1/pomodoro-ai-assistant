<template>
	<view class="page">
		<view class="header">
			<view class="hello-wrap">
				<text class="hello">{{ greeting }}，{{ user.username || t('user') }}</text>
				<view class="level">Lv.{{ user.level || 0 }} · {{ user.points || 0 }} {{ t('pointsUnit') }}</view>
			</view>
			<text class="logout" @click="logout">{{ t('logout') }}</text>
		</view>

		<!-- 计时主体：进度环 + 关联任务 + 操作按钮 -->
		<view class="hero">
			<pomodoro-timer :time="displayTime" :status="statusText" :task-name="runningTaskName" :progress="ringProgress" />

			<!-- 关联任务（仅未开始时可选） -->
			<view v-if="!running" class="task-pick" @click="showTaskPick = true">
				<text class="tp-icon">📌</text>
				<text class="tp-label">{{ t('linkedTask') }}</text>
				<text class="tp-value">{{ selectedTaskName }}</text>
				<text class="tp-arrow">›</text>
			</view>

			<view class="actions" :class="{ 'actions-running': running }">
				<button v-if="!running" class="btn start" @click="start">{{ t('startFocus') }}</button>
				<template v-else>
					<button class="btn complete" @click="complete">{{ t('complete') }}</button>
					<button class="btn interrupt" @click="interrupt">{{ t('interrupt') }}</button>
				</template>
			</view>
		</view>

		<!-- 今日概览 -->
		<view class="today-strip">
			<view class="ts-item">
				<text class="ts-icon">🍅</text>
				<view class="ts-info">
					<text class="ts-num">{{ today.completedCount || 0 }}</text>
					<text class="ts-label">{{ t('todayPomodoro') }}</text>
				</view>
			</view>
			<view class="ts-divider"></view>
			<view class="ts-item">
				<text class="ts-icon">⏱</text>
				<view class="ts-info">
					<text class="ts-num">{{ today.totalMinutes || 0 }}</text>
					<text class="ts-label">{{ t('todayMinutes') }}</text>
				</view>
			</view>
			<view class="ts-divider"></view>
			<view class="ts-item">
				<text class="ts-icon">🔥</text>
				<view class="ts-info">
					<text class="ts-num">{{ checkin.streakDays || 0 }}<text class="ts-unit">{{ t('dayUnit') }}</text></text>
					<text class="ts-label">{{ t('streakDays') }}</text>
				</view>
			</view>
		</view>

		<goal-card :goal="goal" @edit="openGoal" />

		<!-- 设置目标弹窗 -->
		<mask-dialog :show="showGoal" :title="t('goalSetTitle')" :cancel-text="t('cancel')" :confirm-text="t('confirm')"
			@close="showGoal = false" @confirm="saveGoal">
			<input class="input" v-model="goalTarget" type="number" :placeholder="t('goalTargetPlaceholder')" placeholder-class="ph" />
		</mask-dialog>

		<!-- 关联任务弹窗 -->
		<task-pick-dialog :show="showTaskPick" :tasks="tasks" :selected-id="selectedTaskId"
			@close="showTaskPick = false" @pick="pickTask" />
	</view>
</template>

<script>
	import { startPomodoro, completePomodoro, interruptPomodoro, pagePomodoro } from '../../api/pomodoro.js'
	import { getGoal, setGoal } from '../../api/goal.js'
	import { listTask } from '../../api/task.js'
	import { pointsSummary } from '../../api/points.js'
	import { getDailyStat } from '../../api/stat.js'
	import { checkinStatus } from '../../api/checkin.js'
	import { clearApiCache } from '../../utils/apiCache.js'

	const TOTAL_SECONDS = 25 * 60
	// 与服务端防作弊上限一致：超过这个时长的番茄无法记为「完成」
	const MAX_FOCUS_SECONDS = 4 * 60 * 60

	export default {
		data() {
			return {
				user: {},
				running: false,
				pomodoroId: null,
				timerSeconds: TOTAL_SECONDS,
				timer: null,
				startedAt: 0,
				vibrated: false,
				goal: null,
				showGoal: false,
				goalTarget: '',
				tasks: [],
				selectedTaskId: null,
				showTaskPick: false,
				pendingFocusId: null,
				today: {},
				checkin: {}
			}
		},
		computed: {
			displayTime() {
				const m = Math.floor(this.timerSeconds / 60)
				const s = this.timerSeconds % 60
				return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0')
			},
			statusText() {
				if (!this.running) return this.t('readyFocus')
				if (this.timerSeconds > 0) return this.t('focusing')
				return this.t('timeUp')
			},
			// 进度环：未开始时整圈，计时中按剩余时间递减
			ringProgress() {
				if (!this.running) return 1
				return Math.max(0, Math.min(1, this.timerSeconds / TOTAL_SECONDS))
			},
			greeting() {
				const h = new Date().getHours()
				if (h < 12) return this.t('greetingMorning')
				if (h < 18) return this.t('greetingAfternoon')
				return this.t('greetingEvening')
			},
			// 只有进行中且关联了任务时才在计时下方显示任务名
			runningTaskName() {
				if (!this.running || !this.selectedTaskId) return ''
				return this.selectedTaskName
			},
			selectedTaskName() {
				if (!this.selectedTaskId) return this.t('noTask')
				const task = this.tasks.find((item) => item.id === this.selectedTaskId)
				return task ? task.title : this.t('noTask')
			}
		},
		onShow() {
			const token = uni.getStorageSync('accessToken')
			if (!token) {
				uni.reLaunch({ url: '/pages/login/login' })
				return
			}
			this.user = JSON.parse(uni.getStorageSync('user') || '{}')
			// 任务页点标题「开始专注」带过来的待预选任务
			const focusId = uni.getStorageSync('focusTaskId')
			if (focusId) {
				this.pendingFocusId = focusId
				uni.removeStorageSync('focusTaskId')
			}
			this.loadGoal()
			this.loadTasks()
			this.loadUser()
			this.loadToday()
			this.restoreRunning()
		},
		onUnload() {
			this.clearTimer()
		},
		methods: {
			start() {
				const payload = this.selectedTaskId ? { taskId: this.selectedTaskId } : {}
				startPomodoro(payload)
					.then((data) => {
						this.pomodoroId = data.id
						this.running = true
						this.vibrated = false
						this.syncTimer(data.startTime)
					})
					.catch(() => {})
			},
			complete() {
				if (!this.pomodoroId) return
				completePomodoro(this.pomodoroId)
					.then(() => {
						uni.showToast({ title: this.t('completeToast'), icon: 'none' })
						this.reset()
						this.loadGoal()
						this.loadTasks()
						this.loadUser()
						this.loadToday()
					})
					.catch((err) => {
						// 超过单次上限（4 小时）时服务端必然拒绝「完成」，而记录仍是 RUNNING，
						// 新的番茄也开不了——不主动给出出路，用户只会卡在「点完成→报错→再点」的循环里。
						// 判据用本地已专注时长（计时本就以服务端 startTime 为锚点），不去匹配后端文案。
						if (err && err.code === 400 && this.elapsedSeconds() > MAX_FOCUS_SECONDS) {
							this.confirmOvertimeInterrupt()
						}
					})
			},
			interrupt() {
				if (!this.pomodoroId) return
				uni.showModal({
					title: this.t('interruptTitle'),
					content: this.t('interruptContent'),
					success: (res) => {
						if (!res.confirm) return
						this.doInterrupt()
					}
				})
			},
			// 超时番茄的唯一出路：说明原因后一次确认直接中断，不再叠一层「确定中断吗」
			confirmOvertimeInterrupt() {
				uni.showModal({
					title: this.t('overtimeTitle'),
					content: this.t('overtimeContent'),
					confirmText: this.t('overtimeConfirm'),
					success: (res) => {
						if (!res.confirm) return
						this.doInterrupt()
					}
				})
			},
			doInterrupt() {
				interruptPomodoro(this.pomodoroId, '')
					.then(() => {
						uni.showToast({ title: this.t('interrupted'), icon: 'none' })
						this.reset()
						this.loadToday()
					})
					.catch(() => {})
			},
			elapsedSeconds() {
				if (!this.startedAt) return 0
				return Math.floor((Date.now() - this.startedAt) / 1000)
			},
			loadGoal() {
				getGoal()
					.then((data) => {
						this.goal = data
					})
					.catch(() => {})
			},
			loadTasks() {
				listTask({ pageNum: 1, pageSize: 50, topLevel: true })
					.then((data) => {
						this.tasks = (data.records || []).filter((item) => item.status !== 2)
						// 从任务页跳转过来：任务数据到位后再预选
						if (this.pendingFocusId && !this.running) {
							if (this.tasks.some((item) => item.id === this.pendingFocusId)) {
								this.selectedTaskId = this.pendingFocusId
							}
							this.pendingFocusId = null
						}
						// 选中任务已删除/已完成时取消关联
						if (this.selectedTaskId && !this.tasks.some((item) => item.id === this.selectedTaskId)) {
							this.selectedTaskId = null
						}
					})
					.catch(() => {})
			},
			loadUser() {
				pointsSummary()
					.then((data) => {
						if (!data) return
						this.user = Object.assign({}, this.user, { level: data.level, points: data.points })
						uni.setStorageSync('user', JSON.stringify(this.user))
					})
					.catch(() => {})
			},
			loadToday() {
				getDailyStat().then((d) => { this.today = d || {} }).catch(() => {})
				checkinStatus().then((d) => { this.checkin = d || {} }).catch(() => {})
			},
			// 页面刷新/切回时从服务端恢复进行中的番茄，避免重复开始被 409 卡住
			restoreRunning() {
				pagePomodoro({ pageNum: 1, pageSize: 1, status: 'RUNNING' })
					.then((data) => {
						const record = (data.records || [])[0]
						if (!record) {
							if (this.running && !this.pomodoroId) this.reset()
							return
						}
						this.pomodoroId = record.id
						this.running = true
						if (record.taskId) this.selectedTaskId = record.taskId
						this.syncTimer(record.startTime)
					})
					.catch(() => {})
			},
			pickTask(id) {
				this.selectedTaskId = id
				this.showTaskPick = false
			},
			// 计时以服务端 startTime 为锚点，切后台后仍按真实时间对齐
			syncTimer(startTime) {
				const start = startTime ? new Date(startTime).getTime() : Date.now()
				this.startedAt = isNaN(start) ? Date.now() : start
				this.startTicker()
			},
			startTicker() {
				this.clearTimer()
				this.updateRemaining()
				if (this.timerSeconds > 0) {
					this.timer = setInterval(() => this.updateRemaining(), 1000)
				}
			},
			updateRemaining() {
				if (!this.startedAt) return
				const elapsed = Math.floor((Date.now() - this.startedAt) / 1000)
				this.timerSeconds = Math.max(0, TOTAL_SECONDS - elapsed)
				if (this.timerSeconds <= 0) {
					this.clearTimer()
					// 时间到轻震一下提醒（H5/App 支持，不支持的环境静默忽略）
					if (!this.vibrated) {
						this.vibrated = true
						try { uni.vibrateLong({}) } catch (e) { /* 忽略 */ }
					}
				}
			},
			openGoal() {
				this.goalTarget = this.goal && this.goal.targetPomodoros ? String(this.goal.targetPomodoros) : ''
				this.showGoal = true
			},
			saveGoal() {
				const target = parseInt(this.goalTarget, 10)
				if (!target || target < 1 || target > 200) {
					uni.showToast({ title: this.t('goalTargetRange'), icon: 'none' })
					return
				}
				setGoal(target)
					.then((data) => {
						if (data && data.queued) {
							// 离线：先用本地目标更新卡片，联网后队列重放覆盖服务端
							this.goal = { ...(this.goal || {}), targetPomodoros: target }
							this.showGoal = false
							uni.showToast({ title: this.t('offlineQueued'), icon: 'none' })
							return
						}
						this.goal = data
						this.showGoal = false
						uni.showToast({ title: this.t('saved'), icon: 'none' })
					})
					.catch(() => {})
			},
			reset() {
				this.clearTimer()
				this.running = false
				this.pomodoroId = null
				this.startedAt = 0
				this.timerSeconds = TOTAL_SECONDS
				this.vibrated = false
			},
			clearTimer() {
				if (this.timer) {
					clearInterval(this.timer)
					this.timer = null
				}
			},
			logout() {
				this.clearTimer()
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
		padding: 36rpx 30rpx 150rpx;
		box-sizing: border-box;
	}
	.header {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		padding: 0 6rpx;
	}
	.hello-wrap {
		flex: 1;
		min-width: 0;
		margin-right: 20rpx;
		display: flex;
		flex-direction: column;
	}
	.hello {
		font-size: 40rpx;
		font-weight: bold;
		color: var(--text);
		line-height: 1.3;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.level {
		align-self: flex-start;
		font-size: 24rpx;
		color: var(--primary);
		background: var(--primary-light);
		padding: 6rpx 20rpx;
		border-radius: 24rpx;
		margin-top: 12rpx;
		font-weight: bold;
	}
	.logout {
		flex-shrink: 0;
		white-space: nowrap;
		font-size: 26rpx;
		color: var(--text2);
		background: var(--card);
		padding: 12rpx 26rpx;
		border-radius: 30rpx;
		box-shadow: var(--shadow-sm);
	}
	.hero {
		margin-top: 28rpx;
		background: var(--card);
		border-radius: 36rpx;
		padding: 12rpx 32rpx 36rpx;
		box-shadow: var(--shadow);
	}
	.task-pick {
		display: flex;
		align-items: center;
		margin-top: 32rpx;
		padding: 24rpx 26rpx;
		background: var(--bg);
		border-radius: 24rpx;
	}
	.tp-icon {
		font-size: 28rpx;
		margin-right: 12rpx;
	}
	.tp-label {
		font-size: 26rpx;
		color: var(--text3);
		margin-right: 20rpx;
	}
	.tp-value {
		flex: 1;
		font-size: 28rpx;
		color: var(--text);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: bold;
	}
	.tp-arrow {
		font-size: 36rpx;
		color: var(--text4);
		margin-left: 12rpx;
	}
	.actions {
		margin-top: 36rpx;
		display: flex;
		gap: 24rpx;
	}
	.actions-running {
		margin-top: 44rpx;
	}
	.btn {
		flex: 1;
		height: 96rpx;
		line-height: 96rpx;
		padding: 0;
		margin: 0;
		border-radius: 48rpx;
		font-size: 32rpx;
		font-weight: bold;
		color: #ffffff;
	}
	.start {
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		box-shadow: 0 12rpx 28rpx rgba(242, 90, 74, 0.32);
	}
	.complete {
		background-color: var(--success);
		background-image: linear-gradient(135deg, #4fd17a 0%, #2fb344 100%);
		box-shadow: 0 12rpx 28rpx rgba(47, 179, 68, 0.28);
	}
	.interrupt {
		background: var(--primary-light);
		color: var(--primary);
		box-shadow: none;
	}
	.today-strip {
		display: flex;
		align-items: center;
		margin-top: 24rpx;
		background: var(--card);
		border-radius: 28rpx;
		padding: 24rpx 12rpx;
		box-shadow: var(--shadow-sm);
	}
	.ts-item {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.ts-icon {
		width: 64rpx;
		height: 64rpx;
		line-height: 64rpx;
		text-align: center;
		font-size: 32rpx;
		border-radius: 20rpx;
		background: var(--primary-light);
		margin-right: 14rpx;
		flex-shrink: 0;
	}
	.ts-info {
		display: flex;
		flex-direction: column;
	}
	.ts-num {
		font-size: 34rpx;
		font-weight: bold;
		color: var(--text);
		line-height: 1.2;
	}
	.ts-unit {
		font-size: 22rpx;
		font-weight: normal;
		color: var(--text3);
		margin-left: 4rpx;
	}
	.ts-label {
		font-size: 22rpx;
		color: var(--text3);
		margin-top: 4rpx;
	}
	.ts-divider {
		width: 2rpx;
		height: 52rpx;
		background: var(--border);
	}
	/* 目标弹窗的输入框由插槽传入，样式留在页面侧 */
	.input {
		height: 88rpx;
		background: var(--bg);
		border: 2rpx solid var(--border);
		border-radius: 20rpx;
		padding: 0 24rpx;
		margin-bottom: 20rpx;
		font-size: 30rpx;
		box-sizing: border-box;
	}
	.ph {
		color: var(--text4);
	}
</style>
