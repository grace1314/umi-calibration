
    const names=['left','right','bleft','bright'];
    const labels={left:'左目',right:'右目',bleft:'后左',bright:'后右'};
    let previewFps=3, imageTimer=null, cameraActive=true, cameraControlLocked=false;
    const $=id=>document.getElementById(id);
    const formatBytes=n=>n<1e6?`${(n/1e3).toFixed(1)} KB`:n<1e9?`${(n/1e6).toFixed(1)} MB`:`${(n/1e9).toFixed(2)} GB`;
    async function api(path,options={}) { const r=await fetch(path,options); const d=await r.json(); if(!r.ok) throw new Error(d.error||r.statusText); return d; }
    function updateCameraControlInputs(){
      const disabled=cameraControlLocked||!cameraActive, manual=$('aeMode').value==='manual';
      $('aeMode').disabled=disabled;
      $('exposureRangeInput').disabled=$('exposureNumber').disabled=disabled||!manual;
      $('gainRangeInput').disabled=$('gainNumber').disabled=disabled||!manual;
      $('applyCameraControl').disabled=disabled;
    }
    async function applyCameraControl(){
      try {
        cameraControlLocked=true; updateCameraControlInputs();
        $('cameraControlError').textContent='正在统一应用四路相机参数...';
        await api('/api/camera/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
          ae_mode:$('aeMode').value,
          exposure_us:Number($('exposureNumber').value),
          gain:Number($('gainNumber').value)
        })});
        $('cameraControlError').textContent='四路相机参数已生效。';
        await refreshStatus();
      } catch(e) { $('cameraControlError').textContent=e.message; await refreshStatus(); }
    }
    function refreshImages(){ if(cameraActive) names.forEach(n=>{$(`img-${n}`).src=`/api/camera/${n}.jpg?t=${Date.now()}`;}); }
    function resetImageTimer(){ clearInterval(imageTimer); refreshImages(); imageTimer=setInterval(refreshImages,1000/previewFps); }
    function showService(id,on,starting=false){ const el=$(id); el.textContent=starting?'启动中':(on?'运行中':'已关闭'); el.className=starting?'starting':(on?'on':'off'); }
    async function refreshStatus(){
      try {
        const s=await api('/api/status'); $('deviceDot').classList.add('ok'); $('deviceText').textContent='设备在线';
        $('diskFree').textContent=s.recording.disk.free_gb??'--';
        const battery=s.battery||{};
        if(battery.available){
          const level=battery.percent_valid?`${battery.percent}%`:'电量校准中';
          const voltage=Number.isFinite(battery.voltage_v)?`${battery.voltage_v.toFixed(2)} V`:'-- V';
          $('batteryText').textContent=`${level} · ${voltage} · ${battery.status_label||'未知'}`;
          $('batteryPill').title=battery.percent_valid?'':`电量计当前上报 ${battery.percent??'--'}%，该百分比暂不可信`;
        }else{
          $('batteryText').textContent='未检测到';
          $('batteryPill').title=battery.error||'';
        }
        const service=s.sensor_services; cameraActive=Boolean(service.camera_ready);
        $('cameraGrid').classList.toggle('off',!service.camera_expected); $('cameraGrid').classList.toggle('starting',Boolean(service.camera_starting));
        showService('cameraService',cameraActive,Boolean(service.camera_starting)); showService('imuService',Boolean(service.imu_active),service.imu_state==='activating');
        names.forEach(n=>{const c=s.cameras[n]; $(`meta-${n}`).textContent=`${labels[n]} · ${c.online?'在线':'离线'} · ${c.age_ms??'--'} ms`;});
        const r=s.recording; $('recordState').textContent=r.state.toUpperCase(); $('recordState').className=`record-state ${r.state}`;
        $('captureMode').value=r.capture_mode; $('captureMode').disabled=r.active||['starting','stopping','finalizing'].includes(r.state);
        const mode=r.capture_modes?.[r.capture_mode], single=Boolean(r.single_frame);
        $('modeTopics').textContent=mode?(single?`${mode.label} · 每次写入四路同一时刻图像`:`${mode.label} · 连续录制 ${mode.topics.length} 个话题`):'未知模式';
        $('recordPath').textContent=r.session_dir||'等待开始'; $('elapsed').textContent=`${r.elapsed_s.toFixed(1)} s`; $('recordSize').textContent=formatBytes(r.session_bytes);
        $('recordError').textContent=r.error||service.error||''; $('startBtn').disabled=r.active||r.state==='finalizing'||service.camera_starting; $('stopBtn').disabled=!r.active;
        $('startBtn').textContent=single?'开始标定会话':'开始录制'; $('stopBtn').textContent=single?'停止并封装':'停止录制';
        $('captureBtn').hidden=!single; $('captureBtn').disabled=!r.can_capture; $('captureStats').hidden=!single; $('captureCount').textContent=r.capture_count??0;
        $('keyEvent').textContent=s.keys.last_event||'暂无'; $('imuOnline').textContent=s.imu.online?'在线':'离线';
        ['ax','ay','az','gx','gy','gz'].forEach(k=>{$(k).textContent=Number.isFinite(s.imu[k])?s.imu[k].toFixed(3):'--';});
        const x=s.camera_control, exposureSlider=$('exposureRangeInput'), exposureNumber=$('exposureNumber'), gainSlider=$('gainRangeInput'), gainNumber=$('gainNumber');
        exposureSlider.min=exposureNumber.min=x.exposure_min_us; exposureSlider.max=exposureNumber.max=x.exposure_max_us; exposureSlider.step=exposureNumber.step=x.exposure_step_us;
        gainSlider.min=gainNumber.min=x.gain_min; gainSlider.max=gainNumber.max=x.gain_max; gainSlider.step=gainNumber.step=x.gain_step;
        if(!['exposureRangeInput','exposureNumber','gainRangeInput','gainNumber','aeMode'].includes(document.activeElement?.id)){
          $('aeMode').value=x.ae_mode; exposureSlider.value=exposureNumber.value=x.exposure_us; gainSlider.value=gainNumber.value=x.gain;
        }
        cameraControlLocked=Boolean(x.locked); updateCameraControlInputs();
        $('cameraControlState').textContent=x.ae_mode==='manual'?`AE 已暂停 · 四路固定 ${x.exposure_us} μs / ${Number(x.gain).toFixed(1)}×`:'AE 自动运行 · 曝光与增益由 Rockchip AIQ 调节';
        $('cameraControlError').textContent=service.camera_starting?'正在启动四目相机服务...':(x.restarting?'正在统一应用相机参数...':(x.error||(!service.camera_expected?'仅 IMU 模式下相机服务关闭，相机参数不可调节。':'')));
      } catch(e) { $('deviceDot').classList.remove('ok'); $('deviceText').textContent='连接中断'; $('recordError').textContent=e.message; }
    }
    $('startBtn').onclick=async()=>{try{await api('/api/record/start',{method:'POST'});refreshStatus();}catch(e){$('recordError').textContent=e.message;}};
    $('captureBtn').onclick=async()=>{try{const r=await api('/api/record/capture',{method:'POST'});$('recordError').textContent=`已采集第 ${r.capture_count} 组四目图像。`;refreshStatus();}catch(e){$('recordError').textContent=e.message;}};
    $('stopBtn').onclick=async()=>{try{await api('/api/record/stop',{method:'POST'});refreshStatus();}catch(e){$('recordError').textContent=e.message;}};
    $('captureMode').onchange=async e=>{try{$('recordError').textContent='正在切换传感器服务...';await api('/api/record/mode',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:e.target.value})});$('recordError').textContent='';refreshStatus();}catch(err){$('recordError').textContent=err.message;refreshStatus();}};
    $('aeMode').onchange=updateCameraControlInputs;
    $('exposureRangeInput').oninput=e=>$('exposureNumber').value=e.target.value;
    $('exposureNumber').oninput=e=>$('exposureRangeInput').value=e.target.value;
    $('gainRangeInput').oninput=e=>$('gainNumber').value=e.target.value;
    $('gainNumber').oninput=e=>$('gainRangeInput').value=e.target.value;
    $('applyCameraControl').onclick=applyCameraControl;
    $('fovOverlayToggle').onchange=e=>$('cameraGrid').classList.toggle('hide-fov',!e.target.checked);
    $('fps').oninput=async e=>{previewFps=Number(e.target.value);$('fpsValue').textContent=previewFps;resetImageTimer();await api('/api/preview/fps',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({fps:previewFps})});};
    resetImageTimer(); refreshStatus(); setInterval(refreshStatus,1000);
  