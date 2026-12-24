<template>
	<view class="page">
		<view v-if="!img" class="empty">
			<view class="poster-tip-icon">🖼️</view>
			<text class="tip">{{ t('shareTip') }}</text>
			<button class="btn" @click="generate">{{ t('generatePoster') }}</button>
		</view>
		<template v-else>
			<image class="poster" :src="img" mode="widthFix" @click="preview" />
			<button class="btn" @click="preview">{{ t('previewSave') }}</button>
		</template>
	</view>
</template>

<script>
	import { generatePoster } from '../../api/share.js'

	export default {
		data() {
			return { img: '' }
		},
		methods: {
			generate() {
				uni.showLoading({ title: this.t('generating') })
				generatePoster()
					.then((base64) => { this.img = base64 })
					.catch(() => {})
					.finally(() => { uni.hideLoading() })
			},
			preview() {
				uni.previewImage({ urls: [this.img] })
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
	.empty {
		display: flex;
		flex-direction: column;
		align-items: center;
		margin-top: 120rpx;
		background: var(--card);
		border-radius: 32rpx;
		padding: 60rpx 40rpx;
		box-shadow: var(--shadow-sm);
	}
	.poster-tip-icon {
		width: 140rpx;
		height: 140rpx;
		line-height: 140rpx;
		text-align: center;
		font-size: 72rpx;
		border-radius: 36rpx;
		background: var(--primary-light);
		margin-bottom: 28rpx;
	}
	.tip {
		font-size: 28rpx;
		color: var(--text2);
		margin-bottom: 44rpx;
		text-align: center;
	}
	.btn {
		width: 420rpx;
		height: 88rpx;
		line-height: 88rpx;
		padding: 0;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		color: #ffffff;
		border-radius: 44rpx;
		font-size: 30rpx;
		font-weight: bold;
		margin-top: 24rpx;
		box-shadow: 0 10rpx 24rpx rgba(242, 90, 74, 0.26);
	}
	.poster {
		width: 100%;
		border-radius: 28rpx;
		box-shadow: var(--shadow);
	}
</style>
