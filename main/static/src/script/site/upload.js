window.initImageUpload = () => {
  const upload = new Upload({apiKey: 'public_W142hT33mjMNQDok2cSmshhh6WnQ'});
  window.uploadFile = upload.createFileInputHandler({
    onUploaded: ({fileUrl, fileId}) => {
      const uploadUrl = document.getElementById('upload_url');
      uploadUrl.value = fileUrl;

      const avatar = document.getElementById('avatar');
      avatar.src = fileUrl + '/jpg;w=512;h=512';

      const uploadFileId = document.getElementById('upload_file_id');
      uploadFileId.value = fileId;

      console.log('file id', fileId);
    },
  });
};
