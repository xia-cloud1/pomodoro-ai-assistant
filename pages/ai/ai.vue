<template>
	<view class="page">
		<view class="tabs">
			<text v-for="tab in tabs" :key="tab.k" :class="['tab', mode === tab.k ? 'on' : '']" @click="switchMode(tab.k)">{{ t(tab.name) }}</text>
		</view>

		<!-- 报告模式：日报/周报/月报 -->
		<template v-if="isReport">
			<view class="stats">
				<view class="s-item">
					<text class="s-num">{{ stat.pomodoros || 0 }}</text>
					<text class="s-l">{{ t('pomodoroUnit') }}</text>
				</view>
				<view class="s-item">
					<text class="s-num">{{ stat.minutes || 0 }}</text>
					<text class="s-l">{{ t('minutesUnit') }}</text>
				</view>
				<view class="s-item">
					<text class="s-num">{{ stat.score || 0 }}</text>
					<text class="s-l">{{ mode === 'weekly' ? t('avgFocusLabel') : t('scoreUnit') }}</text>
				</view>
			</view>

			<view class="analysis">
				<text class="a-title">✨ {{ t('aiAnalysis') }}{{ streaming && !analysis ? '（' + t('generating') + '）' : '' }}</text>
				<text class="a-body">{{ analysis || (streaming ? '' : notReadyText) }}</text>
			</view>
		</template>

		<!-- 问答模式 -->
		<view v-else-if="mode === 'ask'" class="panel">
			<textarea class="ta" v-model="askQ" :placeholder="t('askPlaceholder')" placeholder-class="ph" />
			<button class="btn" :disabled="asking" @click="doAsk">{{ asking ? t('thinking') : t('askBtn') }}</button>
			<view v-if="askAnswer" class="answer">
				<text class="a-title">{{ t('answer') }}</text>
				<text class="a-body">{{ askAnswer }}</text>
				<view v-if="askSources.length" class="sources">
					<text class="src-title">{{ t('askSources') }}</text>
					<text v-for="(s, i) in askSources" :key="i" class="src-item">{{ s }}</text>
				</view>
			</view>
		</view>

		<!-- 任务拆分模式 -->
		<view v-else-if="mode === 'split'" class="panel">
			<input class="input" v-model="splitTitle" :placeholder="t('splitTitlePlaceholder')" placeholder-class="ph" />
			<input class="input" v-model="splitDesc" :placeholder="t('splitDescPlaceholder')" placeholder-class="ph" />
			<button class="btn" :disabled="splitting" @click="doSplit">{{ splitting ? t('splitting') : t('splitTaskBtn') }}</button>
			<view v-if="subtasks.length" class="subtasks">
				<text class="a-title">{{ t('subtasks') }}</text>
				<view v-for="(s, i) in subtasks" :key="i" class="subtask">
					<text class="subtask-no">{{ i + 1 }}</text>
					<text class="subtask-text">{{ s }}</text>
				</view>
			</view>
		</view>

		<!-- 黄金专注时段模式 -->
		<view v-else class="panel">
			<view v-if="golden.periods && golden.periods.length">
				<view v-for="(p, i) in golden.periods" :key="i" class="gp">
					<text class="gp-rank">TOP {{ i + 1 }}</text>
					<text class="gp-label">{{ p.label }}</text>
					<text class="gp-cnt">{{ t('gpCnt', { n: p.totalCount, m: p.totalMinutes }) }}</text>
				</view>
				<view v-if="golden.aiSuggestion" class="answer">
					<text class="a-title">✨ {{ t('suggestion') }}</text>
					<text class="a-body">{{ golden.aiSuggestion }}</text>
				</view>
			</view>
			<view v-else class="empty">✨ {{ t('emptyGolden') }}</view>
		</view>
	</view>
</template>

<script>
	import { dailyReport, weeklyReport, monthlyReport, streamWeeklyReport, ask, splitTask, goldenHours, aiStatus } from '../../api/ai.js'

	export default {
		data() {
			return {
				tabs: [
					{ k: 'daily', name: 'tabDaily' },
					{ k: 'weekly', name: 'tabWeekly' },
					{ k: 'monthly', name: 'tabMonthly' },
					{ k: 'ask', name: 'tabAsk' },
					{ k: 'split', name: 'tabSplit' },
					{ k: 'golden', name: 'tabGolden' }
				],
				mode: 'daily',
				stat: {},
				analysis: '',
				streamSeq: 0,
				streaming: false,
				askQ: '',
				askAnswer: '',
				askSources: [],
				asking: false,
				splitTitle: '',
				splitDesc: '',
				subtasks: [],
				splitting: false,
				golden: { periods: [], aiSuggestion: '' },
				aiConfigured: null // null=状态未知，true/false=已取到后端标志
			}
		},
		computed: {
			isReport() {
				return ['daily', 'weekly', 'monthly'].indexOf(this.mode) >= 0
			},
			// 报告文本空位处的兜底文案：区分「服务端未配置 AI」与「已配置但暂无数据/生成失败」
			notReadyText() {
				return this.aiConfigured === false ? this.t('aiUnavailable') : this.t('aiNoData')
			}
		},
		onLoad() {
			aiStatus().then((d) => { this.aiConfigured = !!(d && d.configured) }).catch(() => {})
			this.load()
		},
		methods: {
			switchMode(m) {
				this.mode = m
				this.stat = {}
				this.analysis = ''
				this.streaming = false
				this.streamSeq++ // 使旧的流式回调失效
				if (this.isReport) {
					this.load()
				} else if (m === 'golden') {
					this.loadGolden()
				}
			},
			load() {
				const now = new Date()
				if (this.mode === 'daily') {
					dailyReport().then((d) => {
						this.stat = { pomodoros: d.totalPomodoros, minutes: d.totalMinutes, score: d.focusScore }
						this.analysis = d.aiAnalysis || ''
					}).catch(() => {})
				} else if (this.mode === 'weekly') {
					weeklyReport(null, { statsOnly: true }).then((d) => {
						this.stat = { pomodoros: d.totalPomodoros, minutes: d.totalMinutes, score: d.avgFocusMinutes }
					}).catch(() => {})
					this.streaming = true
					const seq = ++this.streamSeq
					streamWeeklyReport(
						(chunk) => { if (seq === this.streamSeq) this.analysis += chunk },
						() => { if (seq === this.streamSeq) this.streaming = false },
						() => {
							if (seq !== this.streamSeq) return
							this.streaming = false
							if (!this.analysis) this.analysis = this.notReadyText
						}
					)
				} else {
					monthlyReport(now.getFullYear(), now.getMonth() + 1).then((d) => {
						this.stat = { pomodoros: d.summary.totalPomodoros, minutes: d.summary.totalMinutes, score: d.summary.avgFocusScore }
						this.analysis = d.aiAnalysis || ''
					}).catch(() => {})
				}
			},
			doAsk() {
				if (!this.askQ.trim()) {
					uni.showToast({ title: this.t('needQuestion'), icon: 'none' })
					return
				}
				this.asking = true
				this.askAnswer = ''
				this.askSources = []
				ask(this.askQ.trim()).then((d) => {
					this.askAnswer = d.answer || this.notReadyText
					this.askSources = d.sources || []
				}).catch(() => {}).finally(() => { this.asking = false })
			},
			doSplit() {
				if (!this.splitTitle.trim()) {
					uni.showToast({ title: this.t('needTitle'), icon: 'none' })
					return
				}
				this.splitting = true
				this.subtasks = []
				splitTask(this.splitTitle.trim(), this.splitDesc.trim()).then((d) => {
					this.subtasks = d.subtasks || []
					if (!this.subtasks.length) {
						uni.showToast({ title: this.notReadyText, icon: 'none' })
					}
				}).catch(() => {}).finally(() => { this.splitting = false })
			},
			loadGolden() {
				goldenHours().then((d) => { this.golden = d || { periods: [], aiSuggestion: '' } }).catch(() => {})
			}
		}
	}
</script>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		padding: 30rpx 30rpx 60rpx;
	}
	.tabs {
		display: flex;
		flex-wrap: wrap;
		gap: 14rpx;
		margin-bottom: 24rpx;
	}
	.tab {
		width: calc(33.33% - 10rpx);
		box-sizing: border-box;
		text-align: center;
		padding: 22rpx 0;
		font-size: 28rpx;
		color: var(--text2);
		background: var(--card);
		border-radius: 24rpx;
		box-shadow: var(--shadow-sm);
	}
	.tab.on {
		color: #ffffff;
		font-weight: bold;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		box-shadow: 0 8rpx 20rpx rgba(242, 90, 74, 0.26);
	}
	.stats {
		display: flex;
		gap: 16rpx;
		margin-bottom: 24rpx;
	}
	.s-item {
		flex: 1;
		display: flex;
		flex-direction: column;
		align-items: center;
		background: var(--card);
		border-radius: 24rpx;
		padding: 32rpx 0;
		box-shadow: var(--shadow-sm);
	}
	.s-num {
		font-size: 44rpx;
		font-weight: bold;
		color: var(--primary);
		line-height: 1.2;
	}
	.s-l {
		font-size: 22rpx;
		color: var(--text3);
		margin-top: 8rpx;
	}
	.analysis {
		background: var(--card);
		border-radius: 28rpx;
		padding: 30rpx;
		box-shadow: var(--shadow-sm);
	}
	.a-title {
		font-size: 30rpx;
		font-weight: bold;
		color: var(--text);
		display: block;
		margin-bottom: 18rpx;
	}
	.a-body {
		font-size: 28rpx;
		color: var(--text2);
		line-height: 1.8;
		white-space: pre-wrap;
	}
	.panel {
		background: var(--card);
		border-radius: 28rpx;
		padding: 30rpx;
		box-shadow: var(--shadow-sm);
	}
	.ta {
		width: 100%;
		height: 180rpx;
		background: var(--bg);
		border: 2rpx solid var(--border);
		border-radius: 20rpx;
		padding: 20rpx 24rpx;
		margin-bottom: 20rpx;
		font-size: 28rpx;
		box-sizing: border-box;
	}
	.input {
		height: 88rpx;
		background: var(--bg);
		border: 2rpx solid var(--border);
		border-radius: 20rpx;
		padding: 0 24rpx;
		margin-bottom: 20rpx;
		font-size: 28rpx;
		box-sizing: border-box;
	}
	.btn {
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
	.btn[disabled] {
		opacity: 0.6;
	}
	.answer {
		margin-top: 28rpx;
		padding-top: 24rpx;
		border-top: 1rpx solid var(--border-light);
	}
	.sources {
		margin-top: 20rpx;
	}
	.src-title {
		display: block;
		font-size: 24rpx;
		color: var(--text2);
		margin-bottom: 10rpx;
	}
	.src-item {
		display: inline-block;
		font-size: 22rpx;
		color: var(--primary);
		background: var(--primary-light);
		border-radius: 20rpx;
		padding: 6rpx 16rpx;
		margin: 0 10rpx 10rpx 0;
	}
	.subtasks {
		margin-top: 28rpx;
		padding-top: 24rpx;
		border-top: 1rpx solid var(--border-light);
	}
	.subtask {
		display: flex;
		align-items: flex-start;
		padding: 16rpx 0;
		font-size: 28rpx;
		color: var(--text);
		line-height: 1.5;
	}
	.subtask-no {
		width: 40rpx;
		height: 40rpx;
		line-height: 40rpx;
		text-align: center;
		font-size: 22rpx;
		font-weight: bold;
		color: var(--primary);
		background: var(--primary-light);
		border-radius: 50%;
		margin-right: 16rpx;
		flex-shrink: 0;
	}
	.subtask-text {
		flex: 1;
	}
	.gp {
		display: flex;
		flex-direction: column;
		padding: 26rpx;
		background: var(--primary-light);
		border-radius: 24rpx;
		margin-bottom: 18rpx;
	}
	.gp-rank {
		align-self: flex-start;
		font-size: 20rpx;
		font-weight: bold;
		color: #ffffff;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		padding: 4rpx 14rpx;
		border-radius: 16rpx;
		margin-bottom: 12rpx;
	}
	.gp-label {
		font-size: 36rpx;
		font-weight: bold;
		color: var(--primary);
	}
	.gp-cnt {
		font-size: 26rpx;
		color: var(--text3);
		margin-top: 8rpx;
	}
	.empty {
		font-size: 28rpx;
		color: var(--text3);
		text-align: center;
		padding: 60rpx 0;
		line-height: 1.6;
	}
	.ph {
		color: var(--text4);
	}
</style>
