/* 绘圈 · 交互脚本 */
(function(){
  // 樱花飘落
  (function petals(){
    const host = document.querySelector('.petals');
    if(!host) return;
    const n = 14;
    for(let i=0;i<n;i++){
      const p = document.createElement('span');
      p.className = 'petal';
      const s = 8 + Math.random()*12;
      p.style.width = s+'px';
      p.style.height = s+'px';
      p.style.left = Math.random()*100+'%';
      p.style.animationDuration = (7+Math.random()*8)+'s';
      p.style.animationDelay = (Math.random()*6)+'s';
      host.appendChild(p);
    }
  })();

  // toast
  function toast(msg, pink){
    let t = document.querySelector('.toast');
    if(!t){ t = document.createElement('div'); t.className='toast'; document.body.appendChild(t); }
    t.textContent = msg;
    t.classList.toggle('pink', !!pink);
    requestAnimationFrame(()=>t.classList.add('show'));
    clearTimeout(t._h);
    t._h = setTimeout(()=>t.classList.remove('show'), 2200);
  }
  window.pwToast = toast;

  // 移动端汉堡菜单
  const toggle = document.querySelector('.nav-toggle');
  const links = document.querySelector('.nav-links');
  if(toggle && links){
    toggle.addEventListener('click', ()=>links.classList.toggle('open'));
    document.addEventListener('click', e=>{
      if(!e.target.closest('.nav')) links.classList.remove('open');
    });
  }

  // 回到顶部
  const toTop = document.getElementById('toTop');
  if(toTop){
    const onScroll = ()=> toTop.classList.toggle('show', window.scrollY > 420);
    window.addEventListener('scroll', onScroll, {passive:true});
    onScroll();
    toTop.addEventListener('click', ()=> window.scrollTo({top:0, behavior:'smooth'}));
  }

  // 确认弹窗：data-confirm 按钮提交其所在表单
  const confirmModal = document.getElementById('confirmModal');
  document.addEventListener('click', function(e){
    const btn = e.target.closest('[data-confirm-form]');
    if(btn && confirmModal){
      e.preventDefault();
      confirmModal.classList.add('show');
      confirmModal._form = document.getElementById(btn.dataset.confirmForm);
      const text = btn.dataset.confirmText || '删除后将无法恢复，确定要这样做吗？';
      confirmModal.querySelector('.modal-body').textContent = text;
    }
    const yes = e.target.closest('.confirm-yes');
    if(yes && confirmModal && confirmModal._form){
      confirmModal._form.submit();
    }
    if(e.target.classList && e.target.classList.contains('modal')){
      confirmModal.classList.remove('show');
    }
    const close = e.target.closest('[data-close]');
    if(close) confirmModal.classList.remove('show');
  });

  // 上传区：拖拽真正生效 + 图片预览
  const dz = document.getElementById('dropzone');
  const fileInput = document.getElementById('fileInput');
  const preview = document.getElementById('uploadPreview');
  const previewImg = document.getElementById('previewImg');
  const previewName = document.getElementById('previewName');
  const previewMeta = document.getElementById('previewMeta');
  const btnChange = document.getElementById('btnChange');
  const submitBtn = document.getElementById('submitBtn');
  const MAX_MB = 10;

  function handleFile(file){
    if(!file) return;
    if(!file.type || file.type.indexOf('image/') !== 0){
      toast('请选择图片文件（JPG/PNG/WebP/GIF）', false);
      return;
    }
    if(file.size > MAX_MB*1024*1024){
      toast('图片不能超过 '+MAX_MB+'MB', false);
      return;
    }
    const url = URL.createObjectURL(file);
    previewImg.src = url;
    previewName.textContent = file.name;
    previewMeta.textContent = (file.size/1048576).toFixed(2) + ' MB';
    const probe = new Image();
    probe.onload = function(){
      previewMeta.textContent = (file.size/1048576).toFixed(2) + ' MB · ' + probe.width + '×' + probe.height;
    };
    probe.src = url;
    if(dz){ dz.style.display = 'none'; }
    if(preview){ preview.style.display = 'flex'; }
    toast('已选择「'+file.name+'」，可以发布啦', true);
  }

  if(dz && fileInput){
    ['dragenter','dragover'].forEach(function(ev){
      dz.addEventListener(ev, function(e){ e.preventDefault(); dz.classList.add('drag'); });
    });
    ['dragleave','drop'].forEach(function(ev){
      dz.addEventListener(ev, function(e){ e.preventDefault(); dz.classList.remove('drag'); });
    });
    dz.addEventListener('drop', function(e){
      const file = e.dataTransfer.files[0];
      if(file){
        // 真正把拖入的文件绑定到表单输入框
        try{
          const dt = new DataTransfer();
          dt.items.add(file);
          fileInput.files = dt.files;
        }catch(err){ /* 老浏览器降级: 至少展示预览 */ }
        handleFile(file);
      }
    });
    dz.addEventListener('click', function(){ fileInput.click(); });
  }

  if(fileInput){
    fileInput.addEventListener('change', function(){ handleFile(fileInput.files[0]); });
  }
  if(btnChange){
    btnChange.addEventListener('click', function(){
      if(dz){ dz.style.display = ''; }
      if(preview){ preview.style.display = 'none'; }
      if(previewImg){ previewImg.removeAttribute('src'); }
      if(fileInput){ fileInput.value = ''; }
    });
  }
  // 异步上传：fetch 提交 multipart，避免普通表单提交被禁用按钮卡死
  const uploadForm = document.querySelector('form[action="/upload"]');
  if(uploadForm && submitBtn){
    uploadForm.addEventListener('submit', async function(e){
      e.preventDefault();
      if(!fileInput || !fileInput.files.length){
        toast('请先选择一张图片', false);
        return;
      }
      submitBtn.textContent = '⏳ 上传中…';
      submitBtn.disabled = true;
      try{
        const fd = new FormData(uploadForm);
        const resp = await fetch('/upload', { method:'POST', body:fd, redirect:'follow' });
        if(resp.redirected){
          window.location.href = resp.url;   // 上传成功，跳转到图片详情页
          return;
        }
        const html = await resp.text();
        const m = html.match(/\u26a0\ufe0f ([^<]+)/);
        toast('上传失败：' + (m ? m[1].trim() : '未知错误，请重试'), false);
      }catch(err){
        toast('网络错误，请重试', false);
      }
      submitBtn.textContent = '🚀 发布收藏';
      submitBtn.disabled = false;
    });
  }
})();
