const labels = document.documentElement?.lang === 'en' ? {
  imageRetry:'Load image', unmute:'Unmute', mute:'Mute', loading:'Loading video…',
  videoError:'Could not load video. Tap the sound button to retry',
  silentError:'Could not load video. Refresh the page to retry',
} : {
  imageRetry:'Загрузить изображение', unmute:'Включить звук', mute:'Выключить звук',
  loading:'Загрузка видео…',
  videoError:'Не удалось загрузить видео. Нажмите кнопку звука, чтобы повторить',
  silentError:'Не удалось загрузить видео. Обновите страницу, чтобы повторить',
};

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

// Only the home page has a profile. Scroll direction uses a small dead zone so
// trackpad noise and the mobile overscroll bounce do not toggle the card.
function setupProfile() {
  const profile = document.querySelector('.profile');
  if (!profile) return;
  const mobile = matchMedia('(max-width:809.98px)');
  const slot = profile.parentElement;
  const expanded = profile.querySelector('.profile-expanded');
  const compact = profile.querySelector('.profile-compact');
  let collapsed = false;
  let previousY = Math.max(0, window.scrollY);
  let travel = 0;
  let direction = 0;
  let scrollFrame = 0;
  let resizeFrame = 0;
  let maxScroll = 0;

  const setCollapsed = value => {
    if (value === collapsed) return;
    // A keyboard user must not lose focus when a panel becomes inert.
    const active = document.activeElement;
    const links = [...(collapsed ? compact : expanded).querySelectorAll('a')];
    const focusIndex = links.indexOf(active);
    collapsed = value;
    const shown = collapsed ? compact : expanded;
    const hidden = collapsed ? expanded : compact;
    shown.inert = false;
    shown.removeAttribute('aria-hidden');
    profile.classList.toggle('is-collapsed', collapsed);
    if (focusIndex !== -1) shown.querySelectorAll('a')[focusIndex].focus({preventScroll:true});
    hidden.inert = true;
    hidden.setAttribute('aria-hidden', 'true');
  };

  const measure = () => {
    resizeFrame = 0;
    // Measure the untransformed content, including when it is folded away.
    profile.style.setProperty('--profile-viewport-width', `${document.documentElement.clientWidth}px`);
    profile.style.setProperty('--profile-expanded-width', `${expanded.offsetWidth}px`);
    profile.style.setProperty('--profile-expanded-height', `${expanded.offsetHeight}px`);
    slot.style.setProperty('--profile-expanded-height', `${expanded.offsetHeight}px`);
    maxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    previousY = Math.min(maxScroll, Math.max(0, window.scrollY));
    travel = 0;
    if (mobile.matches && previousY > 0) setCollapsed(true);
  };

  const update = () => {
    scrollFrame = 0;
    const y = Math.min(maxScroll, Math.max(0, window.scrollY));
    const delta = y - previousY;
    previousY = y;
    // On phones, upward scrolling keeps the full profile out of the artwork.
    if (mobile.matches) {
      if (y === 0) setCollapsed(false);
      else if (collapsed || y > 80) setCollapsed(true);
      travel = 0;
      return;
    }
    if (y <= 24) {
      setCollapsed(false);
      travel = 0;
      return;
    }
    if (!delta) return;
    const nextDirection = Math.sign(delta);
    travel = nextDirection === direction ? travel + Math.abs(delta) : Math.abs(delta);
    direction = nextDirection;
    if (travel >= 28) {
      if (direction < 0 || y > 80) setCollapsed(direction > 0);
      travel = 0;
    }
  };

  compact.hidden = false;
  profile.classList.add('is-enhanced');
  slot.classList.add('is-enhanced');
  measure();
  setCollapsed(mobile.matches ? previousY > 0 : previousY > 80);
  requestAnimationFrame(() => profile.classList.add('is-animated'));
  window.addEventListener('scroll', () => {
    if (!scrollFrame) scrollFrame = requestAnimationFrame(update);
  }, {passive:true});
  window.addEventListener('resize', () => {
    if (!resizeFrame) resizeFrame = requestAnimationFrame(measure);
  }, {passive:true});
  window.addEventListener('pageshow', () => {
    measure();
    setCollapsed(mobile.matches ? previousY > 0 : previousY > 80);
  });
  document.fonts.ready.then(measure);
}
setupProfile();

// One observer for mobile covers; no work on every scroll frame.
function setupCoverVisibility() {
  const feed = document.querySelector('.project-feed');
  if (!feed || !('IntersectionObserver' in window)) return;
  const mobile = matchMedia('(max-width:809.98px)');
  const covers = feed.querySelectorAll('.project-cover');
  let observer;
  const update = () => {
    observer?.disconnect();
    feed.classList.toggle('has-scroll-color', mobile.matches);
    covers.forEach(cover => cover.classList.remove('is-visible'));
    if (!mobile.matches) return;
    observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        entry.target.classList.toggle('is-visible', entry.intersectionRatio >= .5);
      }
    }, {threshold:.5});
    covers.forEach(cover => observer.observe(cover));
  };
  update();
  mobile.addEventListener('change', update);
}
setupCoverVisibility();

// A failed AVIF/network request gets one independent WebP fallback, then a
// manual retry. Never loop requests when the connection is unavailable.
for (const img of document.querySelectorAll('img[data-fallback]')) {
  let triedFallback = false;
  let retry;
  const fallback = () => matchMedia('(max-width:809.98px)').matches
    ? img.dataset.mobileFallback : img.dataset.fallback;
  const failed = () => {
    if (!triedFallback) {
      triedFallback = true;
      img.closest('picture')?.querySelectorAll('source').forEach(source => source.remove());
      img.removeAttribute('srcset');
      img.src = fallback();
    } else if (!retry) {
      retry = document.createElement('button');
      retry.className = 'image-retry';
      retry.textContent = labels.imageRetry;
      retry.addEventListener('click', event => {
        event.preventDefault();
        img.src = `${fallback()}?retry=${Date.now()}`;
      });
      // Keep interactive controls outside the home card's link.
      (img.closest('figure') || img.parentElement).append(retry);
    }
  };
  img.addEventListener('error', failed);
  img.addEventListener('load', () => { retry?.remove(); retry = null; });
  if (img.complete && img.currentSrc && !img.naturalWidth) failed();
}

// Desktop case panels are tall: start the next images before fast scrolling
// reaches them. Stop observing once requested; never eagerly load the whole case.
if ('IntersectionObserver' in window && matchMedia('(min-width:810px)').matches) {
  const imageObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.loading = 'eager';
      imageObserver.unobserve(entry.target);
    }
  }, {rootMargin:'2400px 0px'});
  document.querySelectorAll('.gallery-image img[loading="lazy"], .video-poster[loading="lazy"]')
    .forEach(img => imageObserver.observe(img));
}

// Native MP4 playback avoids a separate external player for every animation.
// Warm only nearby videos; play visible ones and pause the rest.
function setupVideos() {
  const videos = document.querySelectorAll('video[data-src]');
  if (!videos.length) return;

  const connection = navigator.connection;
  const slowConnection = Boolean(connection?.saveData) || /(^|-)2g$/.test(connection?.effectiveType || '');
  const players = new Map();
  const nearbyObserver = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
    for (const entry of entries) {
      const player = players.get(entry.target);
      player.nearby = entry.isIntersecting;
      if (player.nearby) player.prepare();
      else if (!player.inView) player.release();
    }
  }, {rootMargin:'400px 0px'}) : null;
  const videoObserver = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
    for (const entry of entries) {
      const player = players.get(entry.target);
      player.inView = entry.isIntersecting && entry.intersectionRatio >= .1;
      player.update();
    }
  }, {threshold:[0, .1]}) : null;

  for (const video of videos) {
    const container = video.closest('.media');
    const sound = container.querySelector('.video-sound');
    const status = container.querySelector('.video-status');
    const poster = container.querySelector('.video-poster');
    // Never enable native controls: they dim the entire video on hover/tap.
    video.controls = false;
    const syncSound = () => {
      if (!sound) return;
      sound.setAttribute('aria-pressed', String(!video.muted));
      sound.title = video.muted ? labels.unmute : labels.mute;
    };
    syncSound();
    if (sound) video.addEventListener('volumechange', syncSound);
    let resumeTime = 0;
    video.addEventListener('loadedmetadata', () => {
      if (resumeTime > 0 && resumeTime < video.duration) video.currentTime = resumeTime;
    });
    const player = {
      inView:false,
      nearby:false,
      release() {
        if (!video.getAttribute('src')) return;
        if (video.currentTime > 0) resumeTime = video.currentTime;
        video.pause();
        container.classList.remove('is-playing');
        video.removeAttribute('src');
        video.load(); // Abort the download as well as playback.
      },
      prepare(userInitiated = false) {
        poster.loading = 'eager';
        if (video.getAttribute('src') || (!userInitiated && (slowConnection || reducedMotion.matches))) return;
        video.preload = 'metadata';
        video.src = matchMedia('(max-width:809.98px)').matches || slowConnection
          ? video.dataset.mobileSrc : video.dataset.src;
        video.load();
      },
      play() {
        player.prepare(true);
        if (video.error) video.load();
        status.textContent = labels.loading;
        video.play().catch(() => {
          if (!video.error) status.textContent = '';
          // The sound button also supplies a user gesture if autoplay is blocked.
        });
      },
      update() {
        if (player.inView && !document.hidden && !reducedMotion.matches && !slowConnection) {
          player.play();
        } else {
          video.pause();
          if (!player.nearby || document.hidden) player.release();
        }
      },
    };
    video.addEventListener('playing', () => {
      container.classList.add('is-playing');
      status.textContent = '';
    });
    video.addEventListener('error', () => {
      container.classList.remove('is-playing');
      status.textContent = sound
        ? labels.videoError
        : labels.silentError;
    });
    sound?.addEventListener('click', () => {
      video.muted = !video.muted;
      syncSound();
      if (video.paused || video.error) player.play();
    });
    players.set(video, player);
    if (nearbyObserver) nearbyObserver.observe(video);
    else poster.loading = 'eager';
    videoObserver?.observe(video);
  }
  document.addEventListener('visibilitychange', () => players.forEach(player => player.update()));
  reducedMotion.addEventListener('change', () => players.forEach(player => player.update()));
}
setupVideos();

// Keep bookmarks to the Russian index file on the same short URL as navigation.
const pageLocation = window.location;
if (pageLocation?.pathname.endsWith('/index.html') && /^https?:$/.test(pageLocation.protocol)) {
  const cleanUrl = new URL(pageLocation.href);
  cleanUrl.pathname = cleanUrl.pathname.replace(/index\.html$/, '');
  window.history.replaceState(window.history.state, '', cleanUrl);
}
