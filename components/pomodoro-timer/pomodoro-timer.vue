<template>
	<view class="timer">
		<view class="ring-wrap">
			<view class="glow"></view>
			<view class="ring" :style="ringStyle"></view>
			<view class="core">
				<text class="time">{{ time }}</text>
				<text class="status">{{ status }}</text>
			</view>
		</view>
		<text v-if="taskName" class="running-task">🍅 {{ taskName }}</text>
	</view>
</template>

<script>
	/**
	 * 番茄钟大计时显示。纯展示组件：不做计时，剩余时间与进度由页面按服务端 startTime 算好后传进来。
	 * 进度环用内联 SVG data URI 画（conic-gradient 在小程序端兼容性不稳，SVG 背景图两端一致）。
	 */
	const R = 112
	const CIRCUMFERENCE = 2 * Math.PI * R

	export default {
		name: 'PomodoroTimer',
		props: {
			time: { type: String, default: '00:00' },
			status: { type: String, default: '' },
			// 进行中关联的任务名，未关联/未开始时不传
			taskName: { type: String, default: '' },
			// 剩余进度 0~1：未开始时传 1（整圈），计时中随时间递减
			progress: { type: Number, default: 1 },
			// 进度环颜色，默认番茄红
			color: { type: String, default: '#f25a4a' }
		},
		computed: {
			ringStyle() {
				const p = Math.max(0, Math.min(1, Number(this.progress) || 0))
				const offset = CIRCUMFERENCE * (1 - p)
				const arc = p > 0
					? `<circle cx='120' cy='120' r='${R}' fill='none' stroke='${this.color}' stroke-width='14' stroke-linecap='round' stroke-dasharray='${CIRCUMFERENCE.toFixed(2)}' stroke-dashoffset='${offset.toFixed(2)}' transform='rotate(-90 120 120)'/>`
					: ''
				const svg = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 240'>` +
					`<circle cx='120' cy='120' r='${R}' fill='none' stroke='rgba(140,140,160,0.18)' stroke-width='14'/>` +
					arc + `</svg>`
				return { backgroundImage: `url("data:image/svg+xml,${encodeURIComponent(svg)}")` }
			}
		}
	}
</script>

<style>
	.timer {
		margin-top: 80rpx;
		display: flex;
		flex-direction: column;
		align-items: center;
	}
	.ring-wrap {
		position: relative;
		width: 440rpx;
		height: 440rpx;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.glow {
		position: absolute;
		width: 480rpx;
		height: 480rpx;
		border-radius: 50%;
		background: radial-gradient(circle, rgba(242, 90, 74, 0.14) 0%, rgba(242, 90, 74, 0) 68%);
	}
	.ring {
		position: absolute;
		left: 0;
		top: 0;
		width: 100%;
		height: 100%;
		background-size: 100% 100%;
		background-repeat: no-repeat;
	}
	.core {
		position: relative;
		width: 332rpx;
		height: 332rpx;
		border-radius: 50%;
		background: var(--card);
		box-shadow: 0 16rpx 48rpx rgba(43, 43, 69, 0.1);
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
	}
	.time {
		font-size: 122rpx;
		font-weight: bold;
		color: var(--text);
		letter-spacing: 2rpx;
		line-height: 1.1;
		font-variant-numeric: tabular-nums;
	}
	.status {
		font-size: 24rpx;
		color: var(--text3);
		margin-top: 10rpx;
		padding: 0 24rpx;
		text-align: center;
	}
	.running-task {
		font-size: 28rpx;
		color: var(--primary);
		background: var(--primary-light);
		padding: 10rpx 28rpx;
		border-radius: 32rpx;
		margin-top: 28rpx;
		max-width: 600rpx;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
</style>
