window.initImageUpload = () => {
  const upload = new Upload({apiKey: 'public_W142hT33mjMNQDok2cSmshhh6WnQ'});
  window.uploadFile = upload.createFileInputHandler({
    onBegin: () => {
      document.getElementById('progress').classList.remove('hide');
    },
    onProgress: ({bytesSent, bytesTotal}) => {
      document.getElementById('progress-bar').style.width = `${
        (bytesSent / bytesTotal) * 100
      }%`;
    },
    onUploaded: ({fileUrl, fileId}) => {
      const uploadUrl = document.getElementById('upload_url');
      uploadUrl.value = fileUrl;

      document.getElementById('avatar').src = fileUrl + '/jpg;w=512;h=512';

      const uploadFileId = document.getElementById('upload_file_id');
      uploadFileId.value = fileId;

      document.getElementById('progress').classList.add('hide');
      document.getElementById('progress-bar').style.width = '0';
    },
    tags: ['poures'],
  });
};
