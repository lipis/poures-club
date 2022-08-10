window.initImageUpload = () => {
  const upload = new Upload({apiKey: 'public_W142hT33mjMNQDok2cSmshhh6WnQ'});
  window.uploadFile = upload.createFileInputHandler({
    onUploaded: ({fileUrl, fileId}) => {
      const uploadUrl = document.getElementById('upload_url');
      const avatar = document.getElementById('avatar');
      uploadUrl.value = fileUrl;
      avatar.src = fileUrl + '/jpg;w=512;h=512';
    },
  });
};
