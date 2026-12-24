<template>
	<view class="page">
		<view class="blob blob-1"></view>
		<view class="blob blob-2"></view>

		<view class="hero">
			<view class="logo">🍅</view>
			<view class="brand">{{ t('brand') }}</view>
			<text class="slogan">{{ t('slogan') }}</text>
		</view>

		<view class="card">
			<view class="tabs">
				<view :class="['tab', mode === 'login' ? 'active' : '']" @click="mode = 'login'">{{ t('login') }}</view>
				<view :class="['tab', mode === 'register' ? 'active' : '']" @click="mode = 'register'">{{ t('register') }}</view>
			</view>
			<input class="input" v-model="username" :placeholder="t('username')" placeholder-class="ph" />
			<input class="input" v-model="password" password :placeholder="t('password')" placeholder-class="ph" />
			<button class="btn" :loading="loading" @click="submit">{{ mode === 'login' ? t('login') : t('register') }}</button>
		</view>
	</view>
</template>

<script>
	import { login, register } from '../../api/auth.js'

	export default {
		data() {
			return { mode: 'login', username: '', password: '', loading: false }
		},
		methods: {
			submit() {
				if (!this.username || !this.password) {
					uni.showToast({ title: this.t('needUserPass'), icon: 'none' })
					return
				}
				this.loading = true
				const fn = this.mode === 'login' ? login : register
				fn(this.username, this.password)
					.then((data) => {
						if (this.mode === 'register') {
							uni.showToast({ title: this.t('registerSuccess'), icon: 'none' })
							this.mode = 'login'
							this.password = ''
							return
						}
						uni.setStorageSync('accessToken', data.accessToken)
						uni.setStorageSync('refreshToken', data.refreshToken)
						uni.setStorageSync('user', JSON.stringify(data.user))
						uni.reLaunch({ url: '/pages/index/index' })
					})
					.catch(() => {})
					.finally(() => { this.loading = false })
			}
		}
	}
</script>

<style>
	.page {
		position: relative;
		min-height: 100vh;
		background: var(--bg);
		display: flex;
		flex-direction: column;
		align-items: center;
		padding-top: 140rpx;
		box-sizing: border-box;
		overflow: hidden;
	}
	.blob {
		position: absolute;
		border-radius: 50%;
		opacity: 0.5;
		pointer-events: none;
	}
	.blob-1 {
		width: 520rpx;
		height: 520rpx;
		top: -180rpx;
		right: -160rpx;
		background: radial-gradient(circle, rgba(255, 138, 92, 0.35) 0%, rgba(255, 138, 92, 0) 70%);
	}
	.blob-2 {
		width: 460rpx;
		height: 460rpx;
		bottom: -160rpx;
		left: -140rpx;
		background: radial-gradient(circle, rgba(242, 90, 74, 0.28) 0%, rgba(242, 90, 74, 0) 70%);
	}
	.hero {
		position: relative;
		display: flex;
		flex-direction: column;
		align-items: center;
		margin-bottom: 56rpx;
	}
	.logo {
		width: 132rpx;
		height: 132rpx;
		line-height: 132rpx;
		text-align: center;
		font-size: 76rpx;
		background: var(--card);
		border-radius: 40rpx;
		box-shadow: 0 16rpx 40rpx rgba(242, 90, 74, 0.22);
		margin-bottom: 24rpx;
	}
	.brand {
		font-size: 40rpx;
		font-weight: bold;
		color: var(--text);
	}
	.slogan {
		font-size: 24rpx;
		color: var(--text3);
		margin-top: 10rpx;
	}
	.card {
		position: relative;
		width: 640rpx;
		box-sizing: border-box;
		background: var(--card);
		border-radius: 36rpx;
		padding: 40rpx 40rpx 44rpx;
		box-shadow: var(--shadow);
	}
	.tabs {
		display: flex;
		background: var(--bg);
		border-radius: 36rpx;
		padding: 8rpx;
		margin-bottom: 36rpx;
	}
	.tab {
		flex: 1;
		text-align: center;
		font-size: 30rpx;
		color: var(--text3);
		padding: 16rpx 0;
		border-radius: 28rpx;
	}
	.tab.active {
		color: #ffffff;
		font-weight: bold;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
	}
	.input {
		height: 88rpx;
		background: var(--bg);
		border: 2rpx solid var(--border);
		border-radius: 20rpx;
		padding: 0 24rpx;
		margin-bottom: 24rpx;
		font-size: 30rpx;
		box-sizing: border-box;
	}
	.ph {
		color: var(--text4);
	}
	.btn {
		margin-top: 16rpx;
		height: 92rpx;
		line-height: 92rpx;
		padding: 0;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		color: #ffffff;
		border-radius: 46rpx;
		font-size: 32rpx;
		font-weight: bold;
		box-shadow: 0 12rpx 28rpx rgba(242, 90, 74, 0.32);
	}
</style>
